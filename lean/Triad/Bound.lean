import Triad.Basic

/-!
# Must-repair rules and the kernel bound (milestones L1 and L2)

`docs/04_theory.md`, section 3: Lemma 2 (must-repair), the soundness of the reduction steps, and
Theorem 3 (a repairable instance on which the column rule does not fire has at most
`R + S * (R + K) + K` faulty words).
-/

namespace Triad

variable {W C : Type*} [DecidableEq W] [DecidableEq C]
variable {F : Finset (W × C)} {R S K : ℕ} {X : Finset W} {Y : Finset C}

/-- Lemma 2 (M1): a column with more than `R + K` faulty words is in every repair. -/
theorem col_must_repair (h : IsRepair F R S K X Y) {c : C} (hc : R + K < (colWords F c).card) :
    c ∈ Y := by
  by_contra hcY
  have hsub : colWords F c ⊆ X ∪ eccWords F X Y := by
    intro w hw
    by_cases hwX : w ∈ X
    · exact Finset.mem_union_left _ hwX
    · exact Finset.mem_union_right _
        (mem_eccWords_of_rem h hwX (mem_rem.mpr ⟨mem_colWords.mp hw, hcY⟩))
  have h1 := Finset.card_le_card hsub
  have h2 := Finset.card_union_le X (eccWords F X Y)
  have h3 := h.words_le
  have h4 := h.budget
  omega

/-- Lemma 2 (M2): a word with more than `S + 1` faulty bits is in every repair. -/
theorem word_must_repair (h : IsRepair F R S K X Y) {w : W} (hw : S + 1 < (bits F w).card) :
    w ∈ X := by
  by_contra hwX
  have h1 := h.correctable w hwX
  have h2 : (bits F w).card ≤ (bits F w \ Y).card + Y.card := Finset.card_le_card_sdiff_add_card
  have h3 := h.cols_le
  unfold rem at h1
  omega

/-- Lemma 2 (M2) without a budget: with `K = 0` a word with more than `S` faulty bits is in every repair. -/
theorem word_must_repair_zero (h : IsRepair F R S 0 X Y) {w : W} (hw : S < (bits F w).card) :
    w ∈ X := by
  by_contra hwX
  have h2 : (bits F w).card ≤ (bits F w \ Y).card + Y.card := Finset.card_le_card_sdiff_add_card
  have h3 := h.cols_le
  have hpos : 0 < (rem F Y w).card := by unfold rem; omega
  obtain ⟨c, hc⟩ := Finset.card_pos.mp hpos
  have hmem := mem_eccWords_of_rem h hwX hc
  have h4 := h.budget
  have h5 : 0 < (eccWords F X Y).card := Finset.card_pos.mpr ⟨w, hmem⟩
  omega

/-- Theorem 3 (kernel size): if `F` is repairable and no column has more than `D` faulty words
(the column rule does not fire for `D = R + K`), then `F` has at most `R + S * D + K` faulty words. -/
theorem card_words_le_of_cols (h : IsRepair F R S K X Y) {D : ℕ}
    (hcol : ∀ c ∈ Y, (colWords F c).card ≤ D) : (words F).card ≤ R + S * D + K := by
  have hsub : words F ⊆ X ∪ Y.biUnion (colWords F) ∪ eccWords F X Y := by
    intro w hw
    by_cases hwX : w ∈ X
    · exact Finset.mem_union_left _ (Finset.mem_union_left _ hwX)
    · by_cases hY : ∃ c ∈ Y, (w, c) ∈ F
      · obtain ⟨c, hcY, hc⟩ := hY
        exact Finset.mem_union_left _ (Finset.mem_union_right _
          (Finset.mem_biUnion.mpr ⟨c, hcY, mem_colWords.mpr hc⟩))
      · obtain ⟨c, hc⟩ := mem_words.mp hw
        have hcY : c ∉ Y := fun hcY => hY ⟨c, hcY, hc⟩
        exact Finset.mem_union_right _ (mem_eccWords_of_rem h hwX (mem_rem.mpr ⟨hc, hcY⟩))
  have h1 := Finset.card_le_card hsub
  have h2 := Finset.card_union_le (X ∪ Y.biUnion (colWords F)) (eccWords F X Y)
  have h3 := Finset.card_union_le X (Y.biUnion (colWords F))
  have h4 : (Y.biUnion (colWords F)).card ≤ S * D := by
    calc (Y.biUnion (colWords F)).card ≤ ∑ c ∈ Y, (colWords F c).card := Finset.card_biUnion_le
      _ ≤ Y.card • D := Finset.sum_le_card_nsmul _ _ _ hcol
      _ = Y.card * D := smul_eq_mul _ _
      _ ≤ S * D := Nat.mul_le_mul_right D h.cols_le
  have h5 := h.words_le
  have h6 := h.budget
  omega

/-- Theorem 3 in the form of `docs/04_theory.md`: on a kernel (no column above `R + K`)
a repairable instance has at most `R + S (R + K) + K` faulty words. -/
theorem kernel_bound (h : IsRepair F R S K X Y)
    (hker : ∀ c, (colWords F c).card ≤ R + K) : (words F).card ≤ R + S * (R + K) + K :=
  card_words_le_of_cols h fun c _ => hker c

/-! ## Soundness of the reduction steps -/

/-- Rule D for a column: delete the faults of column `c`. -/
def delCol (F : Finset (W × C)) (c : C) : Finset (W × C) := F.filter fun p => p.2 ≠ c

/-- Delete the faults of word `w` (it has been given a spare word). -/
def delWord (F : Finset (W × C)) (w : W) : Finset (W × C) := F.filter fun p => p.1 ≠ w

theorem mem_delCol {c : C} {p : W × C} : p ∈ delCol F c ↔ p ∈ F ∧ p.2 ≠ c := by
  unfold delCol; rw [Finset.mem_filter]

theorem mem_delWord {w : W} {p : W × C} : p ∈ delWord F w ↔ p ∈ F ∧ p.1 ≠ w := by
  unfold delWord; rw [Finset.mem_filter]

theorem rem_delCol_erase {c : C} (hc : c ∈ Y) (w : W) :
    rem (delCol F c) (Y.erase c) w = rem F Y w := by
  ext d
  rw [mem_rem, mem_rem, mem_delCol, Finset.mem_erase]
  constructor
  · rintro ⟨⟨hF, hd⟩, hY⟩
    exact ⟨hF, fun hdY => hY ⟨hd, hdY⟩⟩
  · rintro ⟨hF, hY⟩
    have hd : d ≠ c := fun e => hY (e ▸ hc)
    exact ⟨⟨hF, hd⟩, fun hh => hY hh.2⟩

theorem rem_delCol_insert {c : C} (Y' : Finset C) (w : W) :
    rem F (insert c Y') w = rem (delCol F c) Y' w := by
  ext d
  rw [mem_rem, mem_rem, mem_delCol, Finset.mem_insert]
  constructor
  · rintro ⟨hF, hY⟩
    exact ⟨⟨hF, fun e => hY (Or.inl e)⟩, fun hdY => hY (Or.inr hdY)⟩
  · rintro ⟨⟨hF, hd⟩, hY⟩
    exact ⟨hF, fun hh => hh.elim hd hY⟩

/-- Forcing a column of the repair: the rest of the repair works on the reduced instance with one
spare column less. -/
theorem IsRepair.delCol (h : IsRepair F R S K X Y) {c : C} (hc : c ∈ Y) :
    IsRepair (delCol F c) R (S - 1) K X (Y.erase c) where
  words_le := h.words_le
  cols_le := by
    have := Finset.card_erase_of_mem hc
    have := h.cols_le
    omega
  correctable := fun w hw => by rw [rem_delCol_erase hc]; exact h.correctable w hw
  budget := by
    refine le_trans (Finset.card_le_card ?_) h.budget
    intro w hw
    obtain ⟨hwords, hX, hcard⟩ := mem_eccWords.mp hw
    rw [rem_delCol_erase hc] at hcard
    obtain ⟨d, hd⟩ := mem_words.mp hwords
    exact mem_eccWords.mpr ⟨mem_words.mpr ⟨d, (mem_delCol.mp hd).1⟩, hX, hcard⟩

/-- Conversely a repair of the reduced instance plus the forced column repairs the instance. -/
theorem IsRepair.of_delCol {c : C} {Y' : Finset C} (h : IsRepair (Triad.delCol F c) R S K X Y') :
    IsRepair F R (S + 1) K X (insert c Y') where
  words_le := h.words_le
  cols_le := le_trans (Finset.card_insert_le c Y') (Nat.succ_le_succ h.cols_le)
  correctable := fun w hw => by rw [rem_delCol_insert]; exact h.correctable w hw
  budget := by
    refine le_trans (Finset.card_le_card ?_) h.budget
    intro w hw
    obtain ⟨_, hX, hcard⟩ := mem_eccWords.mp hw
    rw [rem_delCol_insert] at hcard
    obtain ⟨d, hd⟩ := Finset.card_pos.mp (by omega : 0 < (rem (Triad.delCol F c) Y' w).card)
    exact mem_eccWords.mpr ⟨mem_words.mpr ⟨d, (mem_rem.mp hd).1⟩, hX, hcard⟩

theorem rem_delWord {w v : W} (hv : v ≠ w) (Y : Finset C) : rem (delWord F w) Y v = rem F Y v := by
  ext d
  rw [mem_rem, mem_rem, mem_delWord]
  constructor
  · rintro ⟨⟨hF, _⟩, hY⟩
    exact ⟨hF, hY⟩
  · rintro ⟨hF, hY⟩
    exact ⟨⟨hF, hv⟩, hY⟩

theorem rem_delWord_self (w : W) (Y : Finset C) : rem (delWord F w) Y w = ∅ := by
  ext d
  rw [mem_rem, mem_delWord]
  constructor
  · rintro ⟨⟨_, hne⟩, _⟩
    exact absurd rfl hne
  · intro hd
    exact absurd hd (Finset.notMem_empty d)

/-- Forcing a word of the repair: the rest works on the reduced instance with one spare word less. -/
theorem IsRepair.delWord (h : IsRepair F R S K X Y) {w : W} (hw : w ∈ X) :
    IsRepair (delWord F w) (R - 1) S K (X.erase w) Y where
  words_le := by
    have := Finset.card_erase_of_mem hw
    have := h.words_le
    omega
  cols_le := h.cols_le
  correctable := fun v hv => by
    by_cases hvw : v = w
    · subst hvw; rw [rem_delWord_self]; simp
    · rw [rem_delWord hvw]
      exact h.correctable v fun hvX => hv (Finset.mem_erase.mpr ⟨hvw, hvX⟩)
  budget := by
    refine le_trans (Finset.card_le_card ?_) h.budget
    intro v hv
    obtain ⟨hwords, hX, hcard⟩ := mem_eccWords.mp hv
    have hvw : v ≠ w := by
      rintro rfl
      rw [rem_delWord_self] at hcard
      simp at hcard
    rw [rem_delWord hvw] at hcard
    obtain ⟨d, hd⟩ := mem_words.mp hwords
    exact mem_eccWords.mpr ⟨mem_words.mpr ⟨d, (mem_delWord.mp hd).1⟩,
      fun hvX => hX (Finset.mem_erase.mpr ⟨hvw, hvX⟩), hcard⟩

/-- Conversely a repair of the reduced instance plus the forced word repairs the instance. -/
theorem IsRepair.of_delWord {w : W} {X' : Finset W} (h : IsRepair (Triad.delWord F w) R S K X' Y) :
    IsRepair F (R + 1) S K (insert w X') Y where
  words_le := le_trans (Finset.card_insert_le w X') (Nat.succ_le_succ h.words_le)
  cols_le := h.cols_le
  correctable := fun v hv => by
    have hvw : v ≠ w := fun e => hv (e ▸ Finset.mem_insert_self w X')
    rw [← rem_delWord hvw]
    exact h.correctable v fun hvX => hv (Finset.mem_insert_of_mem hvX)
  budget := by
    refine le_trans (Finset.card_le_card ?_) h.budget
    intro v hv
    obtain ⟨_, hX, hcard⟩ := mem_eccWords.mp hv
    have hvw : v ≠ w := fun e => hX (e ▸ Finset.mem_insert_self w X')
    rw [← rem_delWord hvw] at hcard
    obtain ⟨d, hd⟩ := Finset.card_pos.mp (by omega : 0 < (rem (Triad.delWord F w) Y v).card)
    exact mem_eccWords.mpr ⟨mem_words.mpr ⟨d, (mem_rem.mp hd).1⟩,
      fun hvX => hX (Finset.mem_insert_of_mem hvX), hcard⟩

end Triad
