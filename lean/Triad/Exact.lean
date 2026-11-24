import Triad.Basic

/-!
# Exact allocation by column enumeration (milestone L3)

`docs/04_theory.md`, section 4: Lemma 4 (branching) and Theorem 7.  For a fixed set `Y` of replaced
columns the conflict words (two or more faults left) must all get a spare word, and the best use of
the remaining spare words is one single-fault word each.  Hence the minimum number of ECC-reliant
words for `Y` is `max 0 (|single| - (R - |conflict|))`, and trying every `Y` with `|Y| ≤ S` is exact.
This is the algorithm of the RTL enumerator (`rtl/alloc_enum.v`).
-/

namespace Triad

variable {W C : Type*} [DecidableEq W] [DecidableEq C]
variable {F : Finset (W × C)} {R S K : ℕ} {X : Finset W} {Y : Finset C}

/-- Words with two or more faulty bits outside `Y`. -/
def conflict (F : Finset (W × C)) (Y : Finset C) : Finset W :=
  (words F).filter fun w => 2 ≤ (rem F Y w).card

/-- Words with exactly one faulty bit outside `Y`. -/
def single (F : Finset (W × C)) (Y : Finset C) : Finset W :=
  (words F).filter fun w => (rem F Y w).card = 1

theorem mem_conflict {w : W} : w ∈ conflict F Y ↔ w ∈ words F ∧ 2 ≤ (rem F Y w).card := by
  unfold conflict; rw [Finset.mem_filter]

theorem mem_single {w : W} : w ∈ single F Y ↔ w ∈ words F ∧ (rem F Y w).card = 1 := by
  unfold single; rw [Finset.mem_filter]

/-- A word with a fault left is a faulty word. -/
theorem mem_words_of_rem_pos {w : W} (h : 0 < (rem F Y w).card) : w ∈ words F := by
  obtain ⟨c, hc⟩ := Finset.card_pos.mp h
  exact mem_words.mpr ⟨c, (mem_rem.mp hc).1⟩

/-- Lemma 4 (branching): a word with two faulty bits is replaced, or one of the two columns is. -/
theorem branching (h : IsRepair F R S K X Y) {w : W} {c₁ c₂ : C} (hne : c₁ ≠ c₂)
    (h₁ : (w, c₁) ∈ F) (h₂ : (w, c₂) ∈ F) : w ∈ X ∨ c₁ ∈ Y ∨ c₂ ∈ Y := by
  by_contra hcon
  obtain ⟨hX, hY⟩ := not_or.mp hcon
  obtain ⟨hY₁, hY₂⟩ := not_or.mp hY
  exact hne (Finset.card_le_one_iff.mp (h.correctable w hX)
    (mem_rem.mpr ⟨h₁, hY₁⟩) (mem_rem.mpr ⟨h₂, hY₂⟩))

/-- Every conflict word of `Y` is replaced in a repair that uses the columns `Y`. -/
theorem conflict_subset (h : IsRepair F R S K X Y) : conflict F Y ⊆ X := by
  intro w hw
  by_contra hX
  have h1 := h.correctable w hX
  have h2 := (mem_conflict.mp hw).2
  omega

/-- Theorem 7, lower bound: with the columns `Y`, at least `|single| - (R - |conflict|)` words rely
on the code, whatever the spare words are used for. -/
theorem single_le (h : IsRepair F R S K X Y) :
    (single F Y).card ≤ (eccWords F X Y).card + (R - (conflict F Y).card) := by
  have hsub : single F Y ⊆ eccWords F X Y ∪ (X \ conflict F Y) := by
    intro w hw
    obtain ⟨hwords, hcard⟩ := mem_single.mp hw
    by_cases hX : w ∈ X
    · refine Finset.mem_union_right _ (Finset.mem_sdiff.mpr ⟨hX, fun hc => ?_⟩)
      have := (mem_conflict.mp hc).2
      omega
    · exact Finset.mem_union_left _ (mem_eccWords.mpr ⟨hwords, hX, hcard⟩)
  have h1 := Finset.card_le_card hsub
  have h2 := Finset.card_union_le (eccWords F X Y) (X \ conflict F Y)
  have h3 := Finset.card_sdiff_add_card_eq_card (conflict_subset h)
  have h4 := h.words_le
  omega

/-- Theorem 7, achievability: if `Y` has at most `S` columns and at most `R` conflict words, giving
spare words to the conflict words and then to single-fault words leaves exactly the lower bound. -/
theorem exists_repair_of_cols (hY : Y.card ≤ S) (hc : (conflict F Y).card ≤ R) :
    ∃ X, IsRepair F R S ((single F Y).card - (R - (conflict F Y).card)) X Y := by
  obtain ⟨T, hTsub, hTcard⟩ := Finset.exists_subset_card_eq
    (min_le_left (single F Y).card (R - (conflict F Y).card))
  refine ⟨conflict F Y ∪ T, ?_, hY, ?_, ?_⟩
  · have h1 := Finset.card_union_le (conflict F Y) T
    have h2 := min_le_right (single F Y).card (R - (conflict F Y).card)
    omega
  · intro w hw
    by_contra hgt
    have h2 : 2 ≤ (rem F Y w).card := by omega
    have h0 : 0 < (rem F Y w).card := by omega
    exact hw (Finset.mem_union_left _ (mem_conflict.mpr ⟨mem_words_of_rem_pos h0, h2⟩))
  · have hsub : eccWords F (conflict F Y ∪ T) Y ⊆ single F Y \ T := by
      intro w hw
      obtain ⟨hwords, hX, hcard⟩ := mem_eccWords.mp hw
      exact Finset.mem_sdiff.mpr ⟨mem_single.mpr ⟨hwords, hcard⟩,
        fun hT => hX (Finset.mem_union_right _ hT)⟩
    have h1 := Finset.card_le_card hsub
    have h2 := Finset.card_sdiff_add_card_eq_card hTsub
    omega

/-- Theorem 7: the instance is repairable iff some column set `Y` with `|Y| ≤ S` has at most `R`
conflict words and its single-fault words fit in the budget plus the spare words left over. -/
theorem repairable_iff_enum :
    (∃ X Y, IsRepair F R S K X Y) ↔
      ∃ Y : Finset C, Y.card ≤ S ∧ (conflict F Y).card ≤ R ∧
        (single F Y).card ≤ K + (R - (conflict F Y).card) := by
  constructor
  · rintro ⟨X, Y, h⟩
    have h1 := Finset.card_le_card (conflict_subset h)
    have h2 := h.words_le
    have h3 := single_le h
    have h4 := h.budget
    exact ⟨Y, h.cols_le, by omega, by omega⟩
  · rintro ⟨Y, hY, hc, hs⟩
    obtain ⟨X, h⟩ := exists_repair_of_cols (F := F) hY hc
    exact ⟨X, Y, h.words_le, h.cols_le, h.correctable, le_trans h.budget (by omega)⟩

/-- Theorem 7, optimisation form: `E` is the least number of ECC-reliant words over all repairs
with `R` spare words and `S` spare columns iff it is the least value of
`|single| - (R - |conflict|)` over the admissible column sets. -/
theorem min_ecc_eq_enum (E : ℕ) :
    ((∃ X Y, IsRepair F R S E X Y) ∧ ∀ E' X Y, IsRepair F R S E' X Y → E ≤ E') ↔
      ((∃ Y : Finset C, Y.card ≤ S ∧ (conflict F Y).card ≤ R ∧
          (single F Y).card - (R - (conflict F Y).card) ≤ E) ∧
        ∀ Y : Finset C, Y.card ≤ S → (conflict F Y).card ≤ R →
          E ≤ (single F Y).card - (R - (conflict F Y).card)) := by
  constructor
  · rintro ⟨⟨X, Y, h⟩, hmin⟩
    refine ⟨⟨Y, h.cols_le, ?_, ?_⟩, ?_⟩
    · have h1 := Finset.card_le_card (conflict_subset h)
      have h2 := h.words_le
      omega
    · have h3 := single_le h
      have h4 := h.budget
      omega
    · intro Y' hY' hc'
      obtain ⟨X', h'⟩ := exists_repair_of_cols (F := F) hY' hc'
      exact hmin _ X' Y' h'
  · rintro ⟨⟨Y, hY, hc, hE⟩, hmin⟩
    obtain ⟨X, h⟩ := exists_repair_of_cols (F := F) hY hc
    refine ⟨⟨X, Y, h.words_le, h.cols_le, h.correctable, le_trans h.budget hE⟩, ?_⟩
    intro E' X' Y' h'
    have h1 := Finset.card_le_card (conflict_subset h')
    have h2 := h'.words_le
    have h3 := single_le h'
    have h4 := h'.budget
    have h5 := hmin Y' h'.cols_le (by omega)
    omega

end Triad
