import Triad.Exact

/-!
# The branching search (milestone L3, second part)

`docs/04_theory.md`, section 4: Theorem 6 and the set identity behind Lemma 5.

The search starts from `(∅, ∅)`.  At a node `(X, Y)` a rule `pick` either reports that there is no
conflict word, and the node is a leaf, or names a conflict word `w` with two remaining faults
`c₁ ≠ c₂`; the search then tries `w` as a spare word (if one is left) and `c₁`, `c₂` as spare
columns (if one is left).  `leaf_complete` says that for every repair there is a leaf contained in
it, whatever conflict `pick` chooses.  So the best completion of the leaves is a best repair.
`eccWords_extend` describes the completions of a leaf: the ECC-reliant words of an extension are
those of the leaf minus the words given a spare word and the words whose single fault is in a new
spare column.  Different columns therefore remove disjoint sets of words, which is the additivity
used by the buy-back step.

Not formalised: that taking the largest gains first maximises an additive gain, and the count of
at most `3 ^ (R + S)` leaves (every step uses one spare and has three branches).
-/

namespace Triad

open Finset

variable {W C : Type*} [DecidableEq W] [DecidableEq C]
variable {F : Finset (W × C)} {R S K : ℕ}

/-- `w` is outside `X` and keeps the two different faults `c₁`, `c₂` outside `Y`. -/
structure IsConflict (F : Finset (W × C)) (X : Finset W) (Y : Finset C) (w : W) (c₁ c₂ : C) :
    Prop where
  not_mem : w ∉ X
  ne : c₁ ≠ c₂
  left : c₁ ∈ rem F Y w
  right : c₂ ∈ rem F Y w

/-- No word outside `X` keeps two faults outside `Y`. -/
def ConflictFree (F : Finset (W × C)) (X : Finset W) (Y : Finset C) : Prop :=
  ∀ w, w ∉ X → (rem F Y w).card ≤ 1

/-- `Leaf F pick R S X Y X₀ Y₀`: `(X₀, Y₀)` is a leaf of the search tree below the node `(X, Y)`. -/
inductive Leaf (F : Finset (W × C)) (pick : Finset W → Finset C → Option (W × C × C)) (R S : ℕ) :
    Finset W → Finset C → Finset W → Finset C → Prop
  | stop {X Y} : pick X Y = none → Leaf F pick R S X Y X Y
  | word {X Y X₀ Y₀ w c₁ c₂} : pick X Y = some (w, c₁, c₂) → X.card < R →
      Leaf F pick R S (insert w X) Y X₀ Y₀ → Leaf F pick R S X Y X₀ Y₀
  | col₁ {X Y X₀ Y₀ w c₁ c₂} : pick X Y = some (w, c₁, c₂) → Y.card < S →
      Leaf F pick R S X (insert c₁ Y) X₀ Y₀ → Leaf F pick R S X Y X₀ Y₀
  | col₂ {X Y X₀ Y₀ w c₁ c₂} : pick X Y = some (w, c₁, c₂) → Y.card < S →
      Leaf F pick R S X (insert c₂ Y) X₀ Y₀ → Leaf F pick R S X Y X₀ Y₀

/-- Theorem 6, completeness of the search: for every repair `(Xs, Ys)` and every node contained
in it there is a leaf below the node that is contained in the repair and has no conflict word. -/
theorem leaf_complete {pick : Finset W → Finset C → Option (W × C × C)}
    (hsome : ∀ X Y w c₁ c₂, pick X Y = some (w, c₁, c₂) → IsConflict F X Y w c₁ c₂)
    (hnone : ∀ X Y, pick X Y = none → ConflictFree F X Y)
    {Xs : Finset W} {Ys : Finset C} (h : IsRepair F R S K Xs Ys) :
    ∀ (n : ℕ) (X : Finset W) (Y : Finset C), X ⊆ Xs → Y ⊆ Ys →
      (Xs.card - X.card) + (Ys.card - Y.card) = n →
      ∃ X₀ Y₀, Leaf F pick R S X Y X₀ Y₀ ∧ X₀ ⊆ Xs ∧ Y₀ ⊆ Ys ∧ ConflictFree F X₀ Y₀ := by
  intro n
  induction n using Nat.strong_induction_on with
  | _ n ih =>
    intro X Y hX hY hn
    have hXc := card_le_card hX
    have hYc := card_le_card hY
    have hR := h.words_le
    have hS := h.cols_le
    rcases hp : pick X Y with _ | ⟨w, c₁, c₂⟩
    · exact ⟨X, Y, Leaf.stop hp, hX, hY, hnone X Y hp⟩
    · have hc := hsome X Y w c₁ c₂ hp
      rcases branching h hc.ne (mem_rem.mp hc.left).1 (mem_rem.mp hc.right).1 with hw | h1 | h2
      · have hsub : insert w X ⊆ Xs := insert_subset hw hX
        have hcard := card_insert_of_notMem hc.not_mem
        have hle := card_le_card hsub
        obtain ⟨X₀, Y₀, hl, a, b, c⟩ := ih _ (by omega) (insert w X) Y hsub hY rfl
        exact ⟨X₀, Y₀, Leaf.word hp (by omega) hl, a, b, c⟩
      · have hsub : insert c₁ Y ⊆ Ys := insert_subset h1 hY
        have hcard := card_insert_of_notMem (mem_rem.mp hc.left).2
        have hle := card_le_card hsub
        obtain ⟨X₀, Y₀, hl, a, b, c⟩ := ih _ (by omega) X (insert c₁ Y) hX hsub rfl
        exact ⟨X₀, Y₀, Leaf.col₁ hp (by omega) hl, a, b, c⟩
      · have hsub : insert c₂ Y ⊆ Ys := insert_subset h2 hY
        have hcard := card_insert_of_notMem (mem_rem.mp hc.right).2
        have hle := card_le_card hsub
        obtain ⟨X₀, Y₀, hl, a, b, c⟩ := ih _ (by omega) X (insert c₂ Y) hX hsub rfl
        exact ⟨X₀, Y₀, Leaf.col₂ hp (by omega) hl, a, b, c⟩

/-- Theorem 6: every repair contains a conflict-free leaf of the search started at `(∅, ∅)`. -/
theorem exists_leaf {pick : Finset W → Finset C → Option (W × C × C)}
    (hsome : ∀ X Y w c₁ c₂, pick X Y = some (w, c₁, c₂) → IsConflict F X Y w c₁ c₂)
    (hnone : ∀ X Y, pick X Y = none → ConflictFree F X Y)
    {Xs : Finset W} {Ys : Finset C} (h : IsRepair F R S K Xs Ys) :
    ∃ X₀ Y₀, Leaf F pick R S ∅ ∅ X₀ Y₀ ∧ X₀ ⊆ Xs ∧ Y₀ ⊆ Ys ∧ ConflictFree F X₀ Y₀ :=
  leaf_complete hsome hnone h _ ∅ ∅ (empty_subset _) (empty_subset _) rfl

/-- The search never spends more spares than allowed. -/
theorem Leaf.card_le {pick : Finset W → Finset C → Option (W × C × C)} {X Y X₀ Y₀}
    (hl : Leaf F pick R S X Y X₀ Y₀) (hX : X.card ≤ R) (hY : Y.card ≤ S) :
    X₀.card ≤ R ∧ Y₀.card ≤ S := by
  induction hl with
  | stop _ => exact ⟨hX, hY⟩
  | @word X Y X₀ Y₀ w c₁ c₂ _ hlt _ ih =>
    exact ih (le_trans (card_insert_le w X) (by omega)) hY
  | @col₁ X Y X₀ Y₀ w c₁ c₂ _ hlt _ ih =>
    exact ih hX (le_trans (card_insert_le c₁ Y) (by omega))
  | @col₂ X Y X₀ Y₀ w c₁ c₂ _ hlt _ ih =>
    exact ih hX (le_trans (card_insert_le c₂ Y) (by omega))

theorem rem_subset_of_subset {Y₀ Y₁ : Finset C} (hY : Y₀ ⊆ Y₁) (w : W) :
    rem F Y₁ w ⊆ rem F Y₀ w := by
  intro c hc
  obtain ⟨hF, hn⟩ := mem_rem.mp hc
  exact mem_rem.mpr ⟨hF, fun h => hn (hY h)⟩

/-- An extension of a conflict-free node is conflict-free. -/
theorem ConflictFree.extend {X₀ X₁ : Finset W} {Y₀ Y₁ : Finset C} (hcf : ConflictFree F X₀ Y₀)
    (hX : X₀ ⊆ X₁) (hY : Y₀ ⊆ Y₁) : ConflictFree F X₁ Y₁ := fun w hw =>
  le_trans (card_le_card (rem_subset_of_subset hY w)) (hcf w fun h => hw (hX h))

/-- Lemma 5 (what a completion of a leaf removes): the ECC-reliant words of an extension of a
conflict-free node are those of the node, minus the words given a spare word, minus the words
whose remaining fault lies in a newly replaced column. -/
theorem eccWords_extend {X₀ X₁ : Finset W} {Y₀ Y₁ : Finset C} (hcf : ConflictFree F X₀ Y₀)
    (hX : X₀ ⊆ X₁) (hY : Y₀ ⊆ Y₁) :
    eccWords F X₁ Y₁ = (eccWords F X₀ Y₀).filter fun w => w ∉ X₁ ∧ ¬ rem F Y₀ w ⊆ Y₁ := by
  ext w
  rw [mem_filter, mem_eccWords, mem_eccWords]
  constructor
  · rintro ⟨hwords, hwX, hcard⟩
    have hwX₀ : w ∉ X₀ := fun h => hwX (hX h)
    have h1 := hcf w hwX₀
    have h2 := card_le_card (rem_subset_of_subset (F := F) hY w)
    obtain ⟨d, hd⟩ := card_pos.mp (by omega : 0 < (rem F Y₁ w).card)
    refine ⟨⟨hwords, hwX₀, by omega⟩, hwX, fun hsub => ?_⟩
    exact (mem_rem.mp hd).2 (hsub (rem_subset_of_subset hY w hd))
  · rintro ⟨⟨hwords, _, hcard⟩, hwX, hns⟩
    obtain ⟨d, hd, hdY⟩ := not_subset.mp hns
    have hd1 : d ∈ rem F Y₁ w := mem_rem.mpr ⟨(mem_rem.mp hd).1, hdY⟩
    have h2 := card_le_card (rem_subset_of_subset (F := F) hY w)
    have h3 : 0 < (rem F Y₁ w).card := card_pos.mpr ⟨d, hd1⟩
    exact ⟨hwords, hwX, by omega⟩

end Triad
