/-!
# Q67 · Finite choices, stopping and delivery

A bounded specification for the SSM experiments. A world set is closed evidence.
A request has a finite answer type. A policy only resolves offered actions.
The proofs below concern this model and its stated hypotheses. They do not
certify a particular Python reader, its statistical accuracy or a remote service.
-/

namespace SSMChoiceTree

/-! ## Q58v and Q59 · Feasibility before selection -/

/-- All restricted growth strings, built by appending an existing or fresh block. -/
def partitions : Nat → List (List Nat)
  | 0 => [[]]
  | n + 1 => (partitions n).flatMap fun p =>
      let next := p.foldl (fun m i => max m (i + 1)) 0
      (List.range (next + 1)).map fun i => p ++ [i]

/-- Enumerate one feasible slot for each report. -/
def assignments : List (List Nat) → List (List Nat)
  | [] => [[]]
  | choices :: rest => choices.flatMap fun c => (assignments rest).map (c :: ·)

/-- Equality of slots agrees exactly with equality of event labels.
    Different blocks require different slots. -/
def realizes (p slots : List Nat) : Bool :=
  let rows := p.zip slots
  p.length == slots.length &&
    rows.all fun a => rows.all fun b => (a.1 == b.1) == (a.2 == b.2)

/-- Slots 0, 1 and 2 are North morning, South morning and North afternoon.
    These are four positive reports. N denotes North. -/
def feasible (third : List Nat) : List (List Nat) :=
  let slots := assignments [[0,1], [0,1], third, [0,2]]
  (partitions 4).filter fun p => slots.any (realizes p)

theorem q58v_hall :
    (partitions 4).length = 15 ∧
    ((partitions 4).filter fun p => p.all (· < 3)).length = 14 ∧
    (feasible [0,1]).length = 11 ∧ (feasible [0,2]).length = 12 ∧
    [0,1,2,0] ∉ feasible [0,1] ∧ [0,1,2,0] ∈ feasible [0,2] := by
  decide +kernel

variable {P T : Type}

/-- Marginal membership forgets the coupling between event partition and truth. -/
def projected (j : List (P × T)) (p : P) (t : T) : Prop :=
  p ∈ j.map Prod.fst ∧ t ∈ j.map Prod.snd

theorem joint_subset {j : List (P × T)} {p : P} {t : T} (h : (p,t) ∈ j) :
    projected j p t :=
  ⟨List.mem_map.mpr ⟨(p,t), h, rfl⟩, List.mem_map.mpr ⟨(p,t), h, rfl⟩⟩

/-- Q59 codes (2,4) fix the first site to South and leave the second open.
    Both reports express direction zero. The queried direction is one at North.
    If the second site is South, a split requires no South cap. If North, a
    split is mandatory, and a North cap rules out the opposite direction. -/
def joint24 (northCap southCap : Bool) : List (Bool × Bool) :=
  ([false,true] : List Bool).flatMap fun split =>
    [false,true].filterMap fun truth =>
      let south := !split || !southCap
      let north := split && (!truth || !northCap)
      if south || north then some (split, truth) else none

theorem q59_strict :
    projected (joint24 true true) true true ∧
    (true,true) ∉ joint24 true true := by
  unfold projected
  decide

/-- At (2,4,?,?) every partition and every truth value survives each completion,
    yet the joint answer depends on the unopened licenses. -/
theorem q59_marginal_trap :
    (∀ a b p t : Bool, projected (joint24 a b) p t) ∧
    joint24 true true ≠ joint24 false true := by
  unfold projected
  decide

/-! ## Q67a–b · Separate evidence from policy -/

variable {Q S F A B C : Type}

/-- The scheduler has chosen the next question at each request node.
    Continuations can depend only on the available answer or chosen index.
    A resolved frame never selects a world from the closed joint relation. -/
inductive Tree (Q S F A : Type) where
  | ret (value : A)
  | ask (key : Q) (price arity : Nat) (k : Fin arity → Tree Q S F A)
  | offer (state : S) (menu : List F) (k : Fin menu.length → Tree Q S F A)

def bind (t : Tree Q S F A) (f : A → Tree Q S F B) : Tree Q S F B :=
  match t with
  | .ret a => f a
  | .ask q c n k => .ask q c n (fun i => bind (k i) f)
  | .offer st m k => .offer st m (fun i => bind (k i) f)

theorem bind_assoc (t : Tree Q S F A) (f : A → Tree Q S F B) (g : B → Tree Q S F C) :
    bind (bind t f) g = bind t (fun a => bind (f a) g) := by
  induction t with
  | ret a => rfl
  | ask q c n k ih => simp [bind, ih]
  | offer st m k ih => simp [bind, ih]

abbrev Policy (S F : Type) := S → (menu : List F) → Option (Fin menu.length)
abbrev Handler (Q : Type) := Q → (n : Nat) → Option (Fin n)

structure Commitment (F : Type) where
  menu : List F
  index : Fin menu.length

def Commitment.frame (c : Commitment F) : F := c.menu.get c.index

theorem selection_offered (c : Commitment F) : c.frame ∈ c.menu :=
  List.get_mem c.menu c.index

/-- A certified conflict and a certified unknown are values of A. Neither an
    unanswered request nor a voluntary deferral can produce a value of A. -/
inductive Outcome (Q A : Type) where
  | done (a : A)
  | pending (q : Q)
  | defer
  | budget

structure Answer (Q : Type) where
  key : Q
  arity : Nat
  response : Fin arity

structure Receipt (Q F A : Type) where
  outcome : Outcome Q A
  commitments : List (Commitment F) := []
  answers : List (Answer Q) := []
  reads : Nat := 0
  charge : Nat := 0

/-- Fuel bounds all actions. Only answered requests are charged here.
    Failed network attempts and their costs need independent measurement. -/
def run (h : Handler Q) (choose : Policy S F) : Nat → Tree Q S F A → Receipt Q F A
  | _, .ret a => {outcome := .done a}
  | 0, .ask .. | 0, .offer .. => {outcome := .budget}
  | fuel + 1, .ask q price n k =>
    match h q n with
    | none => {outcome := .pending q}
    | some i =>
      let r := run h choose fuel (k i)
      {r with answers := ⟨q,n,i⟩ :: r.answers, reads := r.reads + 1, charge := r.charge + price}
  | fuel + 1, .offer st m k =>
    match choose st m with
    | none => {outcome := .defer}
    | some i =>
      let r := run h choose fuel (k i)
      {r with commitments := ⟨m,i⟩ :: r.commitments}

variable (h : Handler Q) (choose : Policy S F)

theorem empty_menu_defers (fuel : Nat) (st : S)
    (k : Fin ([] : List F).length → Tree Q S F A) :
    (run h choose (fuel + 1) (.offer st [] k)).outcome = .defer := by
  simp only [run]
  cases choose st [] with
  | none => rfl
  | some i => exact Fin.elim0 i

theorem commit_before_readback (fuel : Nat) (st : S) (m : List F)
    (k : Fin m.length → Tree Q S F A) (i : Fin m.length) (pick : choose st m = some i) :
    (run h choose (fuel + 1) (.offer st m k)).commitments =
      ⟨m,i⟩ :: (run h choose fuel (k i)).commitments := by
  simp [run, pick]

/-- A verifier supplies the compatibility test for each response. Unverified
    responses must return true for every world. Commitments have no vote. -/
def remaining {W : Type} (compatible : Answer Q → W → Bool) (worlds : List W)
    (r : Receipt Q F A) : List W :=
  worlds.filter fun w => r.answers.all fun answer => compatible answer w

theorem commitment_is_not_evidence {W : Type} (compatible : Answer Q → W → Bool)
    (worlds : List W) (fuel : Nat) (st : S) (m : List F)
    (k : Fin m.length → Tree Q S F A) (i : Fin m.length) (pick : choose st m = some i) :
    remaining compatible worlds (run h choose (fuel + 1) (.offer st m k)) =
      remaining compatible worlds (run h choose fuel (k i)) := by
  simp [run, pick, remaining]

/-- A uniform bound on every possible continuation, independent of the
    particular handler and scores. -/
def Within : Nat → Tree Q S F A → Prop
  | _, .ret _ => True
  | 0, .ask .. | 0, .offer .. => False
  | n + 1, .ask _ _ _ k => ∀ i, Within n (k i)
  | n + 1, .offer _ _ k => ∀ i, Within n (k i)

theorem progress (fuel : Nat) (t : Tree Q S F A) (bound : Within fuel t) :
    (run h choose fuel t).outcome ≠ .budget := by
  induction fuel generalizing t with
  | zero => cases t <;> simp [Within, run] at bound ⊢
  | succ fuel ih =>
    cases t with
    | ret a => simp [run]
    | ask q price n k =>
      cases he : h q n with
      | none => simp [run, he]
      | some i =>
        simp only [Within, run, he] at bound ⊢
        exact ih (k i) (bound i)
    | offer st m k =>
      cases hp : choose st m with
      | none => simp [run, hp]
      | some i =>
        simp only [Within, run, hp] at bound ⊢
        exact ih (k i) (bound i)

/-- Each action terminates explicitly or passes control with smaller fuel.
    Thus even a policy that defers on every input cannot produce a stuck run. -/
theorem budget_bound (fuel : Nat) (t : Tree Q S F A) :
    (run h choose fuel t).reads + (run h choose fuel t).commitments.length ≤ fuel := by
  induction fuel generalizing t with
  | zero => cases t <;> simp [run]
  | succ fuel ih =>
    cases t with
    | ret a => simp [run]
    | ask q price n k =>
      cases he : h q n with
      | none => simp [run, he]
      | some i =>
        simp only [run, he]
        have := ih (k i)
        omega
    | offer st m k =>
      cases hp : choose st m with
      | none => simp [run, hp]
      | some i =>
        simp only [run, hp, List.length_cons]
        have := ih (k i)
        omega

/-- Handler equality is an assumption about every answer, including absence. -/
theorem replay (other : Handler Q) (agree : ∀ q n, h q n = other q n)
    (fuel : Nat) (t : Tree Q S F A) :
    run h choose fuel t = run other choose fuel t := by
  rw [show h = other from funext fun q => funext (agree q)]

/-! ## Q67d · Certificate pruning and signed margin stability -/

/-- The caller must supply all admissible completions. An empty list, even
    though vacuously constant, provides no certificate. A missing observation
    blocks pruning. A certified empty joint relation is a present observation. -/
def certify [DecidableEq A] (observe : B → Option A) : List B → Option A
  | [] => none
  | b :: bs =>
    match observe b with
    | none => none
    | some a => if bs.all (fun c => decide (observe c = some a)) then some a else none

theorem certify_iff [DecidableEq A] (observe : B → Option A) (pool : List B) (a : A) :
    certify observe pool = some a ↔ pool ≠ [] ∧ ∀ b ∈ pool, observe b = some a := by
  cases pool with
  | nil => simp [certify]
  | cons b bs =>
    cases hb : observe b with
    | none => simp [certify, hb]
    | some x =>
      by_cases he : x = a
      · subst x
        simp [certify, hb, List.all_eq_true]
      · simp [certify, hb, he]

theorem certified_conflict : certify id [some ([] : List Bool)] = some [] := by decide
theorem pending_blocks : certify id [some ([] : List Bool), none] = none := by decide
theorem no_completions : certify id ([] : List (Option Bool)) = none := by decide

def observation (r : Receipt Q F A) : Option A :=
  match r.outcome with
  | .done a => some a
  | _ => none

/-- The certified replacement preserves the named terminal observation only.
    It saves a completed read, and saves charged cost if the omitted read has
    positive price. It need not preserve the original commitment log. -/
theorem prune [DecidableEq A] (pool : List (Handler Q)) (fuel : Nat)
    (q : Q) (price n : Nat) (k : Fin n → Tree Q S F A) (a : A)
    (cert : certify (fun g => observation (run g choose (fuel+1) (.ask q price n k)))
      pool = some a) (admitted : h ∈ pool) :
    (run h choose (fuel+1) (.ask q price n k)).outcome =
      (run h choose (fuel+1) (.ret a)).outcome ∧
    (run h choose (fuel+1) (.ret a)).reads <
      (run h choose (fuel+1) (.ask q price n k)).reads ∧
    (0 < price → (run h choose (fuel+1) (.ret a)).charge <
      (run h choose (fuel+1) (.ask q price n k)).charge) := by
  have hobs := ((certify_iff _ _ _).mp cert).2 h admitted
  cases he : h q n with
  | none => simp [run, he, observation] at hobs
  | some i =>
    simp only [run, he, observation] at hobs ⊢
    cases ho : (run h choose fuel (k i)).outcome <;> simp [ho] at hobs ⊢
    exact ⟨hobs, by omega⟩

/-- Signed fixed-point scores, assuming independent per-score error bounds
    in the same units. The menu and every upstream decision must stay fixed. -/
theorem stable_winner {I : Type} (s t e : I → Int) (winner : I)
    (bounds : ∀ i, s i - e i ≤ t i ∧ t i ≤ s i + e i)
    (gap : ∀ j, j ≠ winner → s winner - s j > e winner + e j) :
    ∀ j, j ≠ winner → t winner > t j := by
  intro j ne
  have := gap j ne
  have := (bounds winner).1
  have := (bounds j).2
  omega

theorem stable_threshold (s t e threshold : Int)
    (bounds : s - e ≤ t ∧ t ≤ s + e)
    (gap : s - e > threshold ∨ s + e < threshold) :
    (s > threshold ↔ t > threshold) ∧ t ≠ threshold := by
  omega

/-! ## OMN-268 · Pointwise semantic delivery accounting -/

theorem partition_rows (a s f : Bool) (offered : s = true → a = true) :
    (1 - a.toNat) + (a.toNat - s.toNat) + s.toNat * (1 - f.toNat) +
      s.toNat * f.toNat = 1 := by
  cases a <;> cases s <;> cases f <;> simp_all

theorem delivery_rows (s f d : Bool) (same : s = true → d = f) :
    d.toNat = s.toNat * f.toNat + (1 - s.toNat) * d.toNat := by
  cases s <;> simp_all

end SSMChoiceTree

#print axioms SSMChoiceTree.q58v_hall
#print axioms SSMChoiceTree.joint_subset
#print axioms SSMChoiceTree.q59_strict
#print axioms SSMChoiceTree.q59_marginal_trap
#print axioms SSMChoiceTree.bind_assoc
#print axioms SSMChoiceTree.selection_offered
#print axioms SSMChoiceTree.empty_menu_defers
#print axioms SSMChoiceTree.commit_before_readback
#print axioms SSMChoiceTree.commitment_is_not_evidence
#print axioms SSMChoiceTree.progress
#print axioms SSMChoiceTree.budget_bound
#print axioms SSMChoiceTree.replay
#print axioms SSMChoiceTree.certify_iff
#print axioms SSMChoiceTree.certified_conflict
#print axioms SSMChoiceTree.pending_blocks
#print axioms SSMChoiceTree.no_completions
#print axioms SSMChoiceTree.prune
#print axioms SSMChoiceTree.stable_winner
#print axioms SSMChoiceTree.stable_threshold
#print axioms SSMChoiceTree.partition_rows
#print axioms SSMChoiceTree.delivery_rows
