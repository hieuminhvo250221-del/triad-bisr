import Triad.Basic

/-!
# Address partitions and several memories (milestone L4)

`docs/04_theory.md`, section 5 (Proposition 8).  The words are split into parts by `part : W → P`
(address partitions of one memory, or the memories of a chip).  Every part `p` has its own set of
replaced columns `Y p`, with its own limit `S p`; the spare words and the ECC budget are shared.
The instance is repairable iff the spare words and the budget can be divided among the parts so
that every part is repairable on its own.  This is what makes the dynamic programme over the parts
exact (`rtl/alloc_dp.v`); with `P` = memories and different `S p` it is the pooled allocation over
heterogeneous memories.
-/

namespace Triad

open Finset

variable {W C P : Type*} [DecidableEq W] [DecidableEq C] [DecidableEq P] [Fintype P]

/-- ECC-reliant words when part `p` uses the columns `Y p`. -/
def peccWords (F : Finset (W × C)) (part : W → P) (X : Finset W) (Y : P → Finset C) : Finset W :=
  (words F).filter fun w => w ∉ X ∧ (rem F (Y (part w)) w).card = 1

/-- A repair with per-part column sets, shared spare words and a shared ECC budget. -/
structure IsPRepair (F : Finset (W × C)) (part : W → P) (R : ℕ) (S : P → ℕ) (K : ℕ)
    (X : Finset W) (Y : P → Finset C) : Prop where
  words_le : X.card ≤ R
  cols_le : ∀ p, (Y p).card ≤ S p
  correctable : ∀ w, w ∉ X → (rem F (Y (part w)) w).card ≤ 1
  budget : (peccWords F part X Y).card ≤ K

/-- The faults of part `p`. -/
def restrict (F : Finset (W × C)) (part : W → P) (p : P) : Finset (W × C) :=
  F.filter fun q => part q.1 = p

variable {F : Finset (W × C)} {part : W → P} {R K : ℕ} {S : P → ℕ}

theorem mem_restrict {p : P} {q : W × C} : q ∈ restrict F part p ↔ q ∈ F ∧ part q.1 = p := by
  unfold restrict; rw [mem_filter]

theorem mem_peccWords {X : Finset W} {Y : P → Finset C} {w : W} :
    w ∈ peccWords F part X Y ↔ w ∈ words F ∧ w ∉ X ∧ (rem F (Y (part w)) w).card = 1 := by
  unfold peccWords; rw [mem_filter]

theorem rem_restrict {p : P} {w : W} (hp : part w = p) (Y : Finset C) :
    rem (restrict F part p) Y w = rem F Y w := by
  ext d
  rw [mem_rem, mem_rem, mem_restrict]
  constructor
  · rintro ⟨⟨hF, _⟩, hY⟩
    exact ⟨hF, hY⟩
  · rintro ⟨hF, hY⟩
    exact ⟨⟨hF, hp⟩, hY⟩

theorem rem_restrict_ne {p : P} {w : W} (hp : part w ≠ p) (Y : Finset C) :
    rem (restrict F part p) Y w = ∅ := by
  ext d
  rw [mem_rem, mem_restrict]
  constructor
  · rintro ⟨⟨_, h⟩, _⟩
    exact absurd h hp
  · intro h
    exact absurd h (notMem_empty d)

/-- A partitioned repair splits into one repair per part; the spare words and ECC-reliant words of
the parts add up to at most `R` and `K`. -/
theorem IsPRepair.split {X : Finset W} {Y : P → Finset C} (h : IsPRepair F part R S K X Y) :
    ∃ r e : P → ℕ, ∑ p, r p ≤ R ∧ ∑ p, e p ≤ K ∧
      ∀ p, ∃ Xp Yp, IsRepair (restrict F part p) (r p) (S p) (e p) Xp Yp := by
  refine ⟨fun p => (X.filter fun w => part w = p).card,
    fun p => (eccWords (restrict F part p) (X.filter fun w => part w = p) (Y p)).card, ?_, ?_, ?_⟩
  · have hX : X.card = ∑ p, (X.filter fun w => part w = p).card :=
      card_eq_sum_card_fiberwise (by intro x _; simp)
    have := h.words_le
    beta_reduce
    omega
  · have hE : (peccWords F part X Y).card =
        ∑ p, ((peccWords F part X Y).filter fun w => part w = p).card :=
      card_eq_sum_card_fiberwise (by intro x _; simp)
    have hle : ∑ p, (eccWords (restrict F part p) (X.filter fun w => part w = p) (Y p)).card ≤
        ∑ p, ((peccWords F part X Y).filter fun w => part w = p).card := by
      refine sum_le_sum fun p _ => card_le_card ?_
      intro w hw
      obtain ⟨hwords, hX, hcard⟩ := mem_eccWords.mp hw
      obtain ⟨c, hc⟩ := mem_words.mp hwords
      obtain ⟨hcF, hp⟩ := mem_restrict.mp hc
      have hp' : part w = p := hp
      rw [rem_restrict hp'] at hcard
      refine mem_filter.mpr ⟨mem_peccWords.mpr ⟨mem_words.mpr ⟨c, hcF⟩, ?_, ?_⟩, hp'⟩
      · exact fun hwX => hX (mem_filter.mpr ⟨hwX, hp'⟩)
      · rw [hp']; exact hcard
    have := h.budget
    beta_reduce
    omega
  · intro p
    refine ⟨X.filter fun w => part w = p, Y p, le_refl _, h.cols_le p, ?_, le_refl _⟩
    intro w hw
    by_cases hp : part w = p
    · rw [rem_restrict hp]
      have hwX : w ∉ X := fun hwX => hw (mem_filter.mpr ⟨hwX, hp⟩)
      have := h.correctable w hwX
      rw [hp] at this
      exact this
    · rw [rem_restrict_ne hp]; simp

/-- Repairs of the parts whose spare words and ECC-reliant words fit `R` and `K` combine into a
partitioned repair. -/
theorem IsPRepair.combine {r e : P → ℕ} (hr : ∑ p, r p ≤ R) (he : ∑ p, e p ≤ K)
    (h : ∀ p, ∃ Xp Yp, IsRepair (restrict F part p) (r p) (S p) (e p) Xp Yp) :
    ∃ X Y, IsPRepair F part R S K X Y := by
  choose Xf Yf hrep using h
  refine ⟨univ.biUnion fun p => (Xf p).filter fun w => part w = p, Yf, ?_, fun p => (hrep p).cols_le,
    ?_, ?_⟩
  · have h1 : (univ.biUnion fun p => (Xf p).filter fun w => part w = p).card ≤
        ∑ p, ((Xf p).filter fun w => part w = p).card := card_biUnion_le
    have h2 : ∑ p, ((Xf p).filter fun w => part w = p).card ≤ ∑ p, r p :=
      sum_le_sum fun p _ => le_trans (card_filter_le _ _) (hrep p).words_le
    omega
  · intro w hw
    have hwX : w ∉ Xf (part w) := fun hwX =>
      hw (mem_biUnion.mpr ⟨part w, mem_univ _, mem_filter.mpr ⟨hwX, rfl⟩⟩)
    have := (hrep (part w)).correctable w hwX
    rw [rem_restrict rfl] at this
    exact this
  · have hsub : peccWords F part (univ.biUnion fun p => (Xf p).filter fun w => part w = p) Yf ⊆
        univ.biUnion fun p => eccWords (restrict F part p) (Xf p) (Yf p) := by
      intro w hw
      obtain ⟨hwords, hX, hcard⟩ := mem_peccWords.mp hw
      obtain ⟨c, hc⟩ := mem_words.mp hwords
      refine mem_biUnion.mpr ⟨part w, mem_univ _, mem_eccWords.mpr ⟨?_, ?_, ?_⟩⟩
      · exact mem_words.mpr ⟨c, mem_restrict.mpr ⟨hc, rfl⟩⟩
      · exact fun hwX => hX (mem_biUnion.mpr ⟨part w, mem_univ _, mem_filter.mpr ⟨hwX, rfl⟩⟩)
      · rw [rem_restrict rfl]; exact hcard
    have h1 := card_le_card hsub
    have h2 : (univ.biUnion fun p => eccWords (restrict F part p) (Xf p) (Yf p)).card ≤
        ∑ p, (eccWords (restrict F part p) (Xf p) (Yf p)).card := card_biUnion_le
    have h3 : ∑ p, (eccWords (restrict F part p) (Xf p) (Yf p)).card ≤ ∑ p, e p :=
      sum_le_sum fun p _ => (hrep p).budget
    omega

/-- Proposition 8: a partitioned instance is repairable iff the shared spare words and the shared
ECC budget can be divided among the parts so that each part is repairable on its own. -/
theorem prepairable_iff :
    (∃ X Y, IsPRepair F part R S K X Y) ↔
      ∃ r e : P → ℕ, ∑ p, r p ≤ R ∧ ∑ p, e p ≤ K ∧
        ∀ p, ∃ Xp Yp, IsRepair (restrict F part p) (r p) (S p) (e p) Xp Yp := by
  constructor
  · rintro ⟨X, Y, h⟩
    exact h.split
  · rintro ⟨r, e, hr, he, h⟩
    exact IsPRepair.combine hr he h

end Triad
