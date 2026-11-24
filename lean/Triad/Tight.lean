import Triad.Bound

/-!
# The kernel bound is attained (milestone L2)

For all `R S K` there is a repairable instance with exactly `R + S * (R + K) + K` faulty words on
which no must-repair rule fires when `S ≥ 1` or `K ≥ 1`:
`S` columns with `R + K` single-fault words each, and `R + K` further single-fault words in private
columns (`R` of them get the spare words, `K` rely on the code).
-/

namespace Triad.Tight

variable (R S K : ℕ)

/-- Words: `S` blocks of `R + K` words, plus `R + K` words with private columns. -/
abbrev TW := (Fin S × Fin (R + K)) ⊕ Fin (R + K)

/-- Columns: `S` shared columns, plus `R + K` private ones. -/
abbrev TC := Fin S ⊕ Fin (R + K)

/-- The column of the single fault of a word. -/
def col : TW R S K → TC R S K
  | Sum.inl (s, _) => Sum.inl s
  | Sum.inr j => Sum.inr j

/-- Position of a word inside its group. -/
def idx : TW R S K → Fin (R + K)
  | Sum.inl (_, j) => j
  | Sum.inr j => j

def tF : Finset (TW R S K × TC R S K) := Finset.univ.image fun w => (w, col R S K w)

def tX : Finset (TW R S K) := (Finset.univ.filter fun j : Fin (R + K) => j.val < R).image Sum.inr

def tY : Finset (TC R S K) := Finset.univ.image Sum.inl

theorem mem_tF {w : TW R S K} {c : TC R S K} : (w, c) ∈ tF R S K ↔ c = col R S K w := by
  unfold tF
  constructor
  · intro h
    obtain ⟨a, _, ha⟩ := Finset.mem_image.mp h
    obtain ⟨rfl, rfl⟩ := Prod.mk.inj ha
    rfl
  · rintro rfl
    exact Finset.mem_image.mpr ⟨w, Finset.mem_univ _, rfl⟩

theorem bits_tF (w : TW R S K) : bits (tF R S K) w = {col R S K w} := by
  ext c
  rw [mem_bits, mem_tF, Finset.mem_singleton]

theorem words_tF : words (tF R S K) = Finset.univ := by
  ext w
  simp only [Finset.mem_univ, iff_true]
  exact mem_words.mpr ⟨col R S K w, (mem_tF R S K).mpr rfl⟩

theorem card_words_tF : (words (tF R S K)).card = R + S * (R + K) + K := by
  rw [words_tF, Finset.card_univ]
  simp only [Fintype.card_sum, Fintype.card_prod, Fintype.card_fin]
  ring

theorem card_colWords_tF (c : TC R S K) : (colWords (tF R S K) c).card ≤ R + K := by
  have h : (colWords (tF R S K) c).card ≤ (Finset.univ : Finset (Fin (R + K))).card := by
    apply Finset.card_le_card_of_injOn (idx R S K)
    · intro w _
      exact Finset.mem_univ _
    · intro w1 h1 w2 h2 he
      have e1 := (mem_tF R S K).mp (mem_colWords.mp h1)
      have e2 := (mem_tF R S K).mp (mem_colWords.mp h2)
      rw [e1] at e2
      rcases w1 with ⟨s1, j1⟩ | j1 <;> rcases w2 with ⟨s2, j2⟩ | j2 <;>
        simp [col, idx] at e2 he ⊢
      · exact ⟨e2, he⟩
      · exact he
  simpa using h

theorem card_tX : (tX R S K).card ≤ R := by
  unfold tX
  refine le_trans Finset.card_image_le ?_
  have h : (Finset.univ.filter fun j : Fin (R + K) => j.val < R).card ≤ (Finset.range R).card := by
    apply Finset.card_le_card_of_injOn Fin.val
    · intro j hj
      exact Finset.mem_range.mpr (Finset.mem_filter.mp hj).2
    · exact Fin.val_injective.injOn
  simpa using h

theorem card_tY : (tY R S K).card ≤ S := by
  unfold tY
  refine le_trans Finset.card_image_le ?_
  simp

theorem rem_inl (s : Fin S) (j : Fin (R + K)) :
    rem (tF R S K) (tY R S K) (Sum.inl (s, j)) = ∅ := by
  ext c
  rw [mem_rem, mem_tF]
  constructor
  · rintro ⟨rfl, hY⟩
    exact absurd (Finset.mem_image.mpr ⟨s, Finset.mem_univ _, rfl⟩) hY
  · intro h
    exact absurd h (Finset.notMem_empty c)

theorem card_eccWords : (eccWords (tF R S K) (tX R S K) (tY R S K)).card ≤ K := by
  have hsub : eccWords (tF R S K) (tX R S K) (tY R S K) ⊆
      (Finset.univ.filter fun j : Fin (R + K) => R ≤ j.val).image Sum.inr := by
    intro w hw
    obtain ⟨_, hX, hcard⟩ := mem_eccWords.mp hw
    rcases w with ⟨s, j⟩ | j
    · rw [rem_inl] at hcard
      simp at hcard
    · refine Finset.mem_image.mpr ⟨j, Finset.mem_filter.mpr ⟨Finset.mem_univ _, ?_⟩, rfl⟩
      by_contra hlt
      exact hX (Finset.mem_image.mpr ⟨j, Finset.mem_filter.mpr ⟨Finset.mem_univ _, by omega⟩, rfl⟩)
  refine le_trans (Finset.card_le_card hsub) (le_trans Finset.card_image_le ?_)
  have h : (Finset.univ.filter fun j : Fin (R + K) => R ≤ j.val).card ≤ (Finset.range K).card := by
    apply Finset.card_le_card_of_injOn fun j => j.val - R
    · intro j hj
      have h1 := (Finset.mem_filter.mp hj).2
      have h2 := j.isLt
      exact Finset.mem_range.mpr (show j.val - R < K by omega)
    · intro j1 h1 j2 h2 he
      have a1 := (Finset.mem_filter.mp h1).2
      have a2 := (Finset.mem_filter.mp h2).2
      apply Fin.ext
      simp only at he
      omega
  simpa using h

/-- The instance is repaired by `R` spare words, `S` spare columns and `K` ECC-reliant words. -/
theorem isRepair : IsRepair (tF R S K) R S K (tX R S K) (tY R S K) where
  words_le := card_tX R S K
  cols_le := card_tY R S K
  correctable := fun w _ => by
    have h : (rem (tF R S K) (tY R S K) w).card ≤ (bits (tF R S K) w).card :=
      Finset.card_le_card Finset.sdiff_subset
    rw [bits_tF] at h
    simpa using h
  budget := card_eccWords R S K

/-- Theorem 3, tightness: a repairable instance with exactly `R + S (R + K) + K` faulty words on
which neither must-repair rule fires (for `S ≥ 1` or `K ≥ 1`). -/
theorem bound_attained (hSK : 1 ≤ S ∨ 1 ≤ K) :
    IsRepair (tF R S K) R S K (tX R S K) (tY R S K) ∧
    (∀ c, (colWords (tF R S K) c).card ≤ R + K) ∧
    (∀ w, (bits (tF R S K) w).card ≤ S + 1) ∧
    (K = 0 → ∀ w, (bits (tF R S K) w).card ≤ S) ∧
    (words (tF R S K)).card = R + S * (R + K) + K := by
  refine ⟨isRepair R S K, card_colWords_tF R S K, ?_, ?_, card_words_tF R S K⟩
  · intro w
    rw [bits_tF]
    simp
  · intro hK w
    rw [bits_tF]
    simp only [Finset.card_singleton]
    omega

end Triad.Tight
