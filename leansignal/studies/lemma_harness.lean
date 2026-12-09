/- Lemma-labelling harness (prepended to every batch file by leansignal/studies/lemma_labels.py).

`ls_run "<spec>" => (tacs)` wraps the proof of one `have`. In active mode it
  1. copies the elaboration state to a dedicated thread (so its heartbeats never
     count against the attempt's own budget),
  2. lifts the goal: clears the earlier `have` hypotheses named in the spec,
  3. runs the attempt's own proof `tacs` (nested `ls_run`s passive), then the
     automation portfolio on the goal, its negation and `False`, each check from
     a fresh copy of the state with a fresh heartbeat budget,
  4. kernel-checks every success as a closed theorem over the lifted context and
     checks its axioms, and appends one JSON line per check to OUT,
then runs `tacs` on the main thread so the attempt continues as written.
In passive mode it only runs `tacs`. -/
import Mathlib
import Aesop
set_option maxHeartbeats 400000

namespace LeanSignalLemma
open Lean Elab Tactic Meta Term

def outPath : System.FilePath := "__OUT__"
def budget : Nat := __BUDGET__
def portfolio : List String := __PORTFOLIO__
def vacuity : List String := __VACUITY__
def allowedAxioms : List Name := [``propext, ``Classical.choice, ``Quot.sound]

def emit (s : String) : IO Unit := do
  let h ← IO.FS.Handle.mk outPath .append
  h.putStrLn s
  h.flush

structure ClearSpec where
  name : Name
  nb : Nat
  nh : Nat
  idx : Nat

def parseClears (s : String) : Array ClearSpec := Id.run do
  let mut out := #[]
  for item in s.splitOn ";" do
    match item.splitOn "/" with
    | [n, nb, nh, idx] =>
      out := out.push { name := Name.mkSimple n, nb := nb.toNat!, nh := nh.toNat!, idx := idx.toNat! }
    | _ => pure ()
  return out

/-- Earlier `have` hypotheses to clear; `false` if a name's count in the context
does not match binders + in-scope haves (ambiguous). -/
def findClears (lctx : LocalContext) (specs : Array ClearSpec) : Array FVarId × Bool := Id.run do
  let mut acc := #[]
  let mut ok := true
  for s in specs do
    let ds := lctx.foldl (init := #[]) fun a d =>
      if !d.isImplementationDetail && d.userName.eraseMacroScopes == s.name then a.push d else a
    if ds.size == s.nb + s.nh && s.nb + s.idx < ds.size then
      acc := acc.push ds[s.nb + s.idx]!.fvarId
    else if ds.size == 0 then
      pure ()  -- consumed (e.g. by `obtain`): nothing left to clear
    else
      ok := false
  return (acc, ok)

def ctxFVars (lctx : LocalContext) : Array Expr :=
  lctx.foldl (init := #[]) fun a d => if d.isImplementationDetail then a else a.push d.toExpr

/-- Close-check: no goals, no errors, no sorry; then add a closed theorem to the
(thread-local) environment, which the kernel checks, and check its axioms. -/
def kernelCheck (g : MVarId) (declName : Name) : TermElabM String := do
  let pf ← instantiateMVars (mkMVar g)
  if pf.hasSorry then return "sorry"
  if pf.hasExprMVar || pf.hasLevelMVar then return "mvar"
  let decl ← g.getDecl
  withLCtx decl.lctx decl.localInstances do
    let fvars := ctxFVars decl.lctx
    let ty ← instantiateMVars (← mkForallFVars fvars (← instantiateMVars decl.type))
    let val ← instantiateMVars (← mkLambdaFVars fvars pf)
    if ty.hasFVar || val.hasFVar || ty.hasMVar || val.hasMVar then return "free"
    let lps := (collectLevelParams (collectLevelParams {} ty) val).params
    try
      addDecl (Declaration.thmDecl { name := declName, levelParams := lps.toList, type := ty, value := val })
    catch e => return "kernel: " ++ ((← e.toMessageData.toString).take 120)
    let env ← getEnv
    let (_, s) := ((Lean.Elab.Command.CollectAxioms.collect declName).run env).run {}
    if s.axioms.all (allowedAxioms.contains ·) then return "ok" else return "axioms"

def runTac (g : MVarId) (tac : Syntax) (passive : Bool) : TermElabM String := do
  let act := evalTactic tac
  let gs ← Tactic.run g (if passive then
      withTheReader Core.Context (fun c => { c with options := c.options.setBool `lsPassive true }) act
    else act)
  Term.synthesizeSyntheticMVarsNoPostponing
  if (← getThe Core.State).messages.hasErrors then return "error"
  if !gs.isEmpty then return "unsolved"
  kernelCheck g (Name.mkSimple "ls_check")

/-- The lifted goal for kind "own"/"pos" (the statement), "neg" (its negation) or "vac" (False). -/
def liftedGoal (g : MVarId) (clears : Array FVarId) (kind : String) : TermElabM MVarId := do
  let g' ← g.tryClearMany clears
  if kind == "own" || kind == "pos" then return g'
  let d ← g'.getDecl
  let ty ← instantiateMVars d.type
  let target := if kind == "neg" then mkNot ty else mkConst ``False
  let m ← mkFreshExprMVarAt d.lctx d.localInstances target
  return m.mvarId!

def jsonLine (fields : List (String × Json)) : String := (Json.mkObj fields).compress

syntax (name := lsRun) "ls_run " str " => " tactic : tactic

@[tactic lsRun] def evalLsRun : Tactic := fun stx => do
  let spec := (stx[1].isStrLit?).getD ""
  let body := stx[3]
  if (← getOptions).getBool `lsPassive then
    evalTactic body
    return
  let parts := spec.splitOn "|"
  let key := parts.getD 0 ""
  let specs := parseClears (parts.getD 1 "")
  let skips := (parts.getD 2 "").splitOn ","
  let mode := parts.getD 3 "a"
  let g ← getMainGoal
  -- in-place status on the main thread: the have's own proof, unlifted, as the attempt runs it
  let situ : TacticM Unit := do
    let errs0 := ((← getThe Core.State).messages.toList.filter (·.severity == .error)).length
    let ok ← try
        evalTactic body
        pure true
      catch e =>
        emit (jsonLine [("key", key), ("check", "situ"), ("result", "error")])
        throw e
    let errs1 := ((← getThe Core.State).messages.toList.filter (·.severity == .error)).length
    let pf ← instantiateMVars (mkMVar g)
    let solved := (← getUnsolvedGoals).isEmpty
    let r := if !ok || errs1 > errs0 then "error" else if pf.hasSorry then "sorry"
      else if solved then "ok" else "unsolved"
    emit (jsonLine [("key", key), ("check", "situ"), ("result", r)])
  if mode == "s" then
    situ
    return
  let (clears, unambiguous) := findClears (← g.getDecl).lctx specs
  let env ← getEnv
  let cctx ← readThe Core.Context
  let cst0 ← getThe Core.State
  let cst := { cst0 with messages := {}, infoState := { cst0.infoState with enabled := false } }
  let mctx ← readThe Meta.Context
  let mst ← getThe Meta.State
  let tctx ← readThe Term.Context
  let tst ← getThe Term.State
  let tactics : List (String × String) := portfolio.map (fun t => (t, t))
  let parse (s : String) : Option Syntax :=
    match Parser.runParserCategory env `tactic s with
    | .ok x => some x
    | .error _ => none
  -- one isolated check: fresh copy of the states, fresh heartbeat budget
  let check (kind : String) (tac : Syntax) (passive : Bool) : IO String := do
    try
      let n ← IO.getNumHeartbeats
      let act : TermElabM String := do
        let g' ← liftedGoal g clears kind
        runTac g' tac passive
      let (r, _) ← act.toIO { cctx with initHeartbeats := n, maxHeartbeats := budget * 1000 }
        cst mctx mst tctx tst
      pure r
    catch e => pure ("exception: " ++ ((toString e).take 120))
  let record (check name result : String) (ms : Nat) : IO Unit :=
    emit (jsonLine [("key", key), ("check", check), ("tactic", name), ("result", result), ("ms", ms)])
  let work : IO Unit := do
    emit (jsonLine [("key", key), ("check", "context"), ("unambiguous", unambiguous),
      ("cleared", clears.size), ("specs", specs.size)])
    let timed (kind name : String) (tac : Syntax) (passive : Bool) : IO String := do
      if skips.contains (kind ++ ":" ++ name) then
        record kind name "skipped" 0
        return "skipped"
      emit (jsonLine [("key", key), ("check", "start"), ("tactic", kind ++ ":" ++ name)])
      let t0 ← IO.monoMsNow
      let r ← check kind tac passive
      record kind name r ((← IO.monoMsNow) - t0)
      return r
    let own ← timed "own" "own" body true
    let mut proved := own == "ok"
    let mut closed := false
    for (name, s) in tactics do
      if closed then break
      if let some tac := parse s then
        if (← timed "pos" name tac false) == "ok" then closed := true
    proved := proved || closed
    if proved then
      for s in vacuity do
        if let some tac := parse s then
          if (← timed "vac" s tac false) == "ok" then break
    else
      for (name, s) in tactics do
        if let some tac := parse s then
          if (← timed "neg" name tac false) == "ok" then break
    emit (jsonLine [("key", key), ("check", "done")])
  let task ← IO.asTask (prio := .dedicated) work
  match ← IO.wait task with
  | .ok _ => pure ()
  | .error e => emit (jsonLine [("key", key), ("check", "worker_error"), ("result", toString e)])
  situ

end LeanSignalLemma

open BigOperators Real Nat Topology Rat
