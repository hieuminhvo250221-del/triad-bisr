import Mathlib.Data.Finset.Card
import Mathlib.Data.Finset.Image
import Mathlib.Data.Finset.Union
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Tactic

/-!
# Tri-resource repair: definitions (milestone L1)

A fault map is a finite set `F` of (word, bit column) pairs.  A repair replaces a set `X` of words by
spare words and a set `Y` of columns by spare columns; every word outside `X` may keep at most one
faulty bit outside `Y` (what a SEC-DED code corrects), and at most `K` words may keep one
(the ECC budget).  This is the problem TRR of `docs/04_theory.md`, section 1.
-/

namespace Triad

variable {W C : Type*} [DecidableEq W] [DecidableEq C]

/-- Words with at least one fault. -/
def words (F : Finset (W × C)) : Finset W := F.image Prod.fst

/-- Faulty bits of word `w`. -/
def bits (F : Finset (W × C)) (w : W) : Finset C := (F.filter fun p => p.1 = w).image Prod.snd

/-- Faulty words of column `c`. -/
def colWords (F : Finset (W × C)) (c : C) : Finset W := (F.filter fun p => p.2 = c).image Prod.fst

/-- Faulty bits of `w` that are not replaced by a spare column. -/
def rem (F : Finset (W × C)) (Y : Finset C) (w : W) : Finset C := bits F w \ Y

/-- Words that rely on the code: not replaced, exactly one faulty bit left. -/
def eccWords (F : Finset (W × C)) (X : Finset W) (Y : Finset C) : Finset W :=
  (words F).filter fun w => w ∉ X ∧ (rem F Y w).card = 1

/-- `(X, Y)` repairs `F` with at most `R` spare words, `S` spare columns and `K` ECC-reliant words. -/
structure IsRepair (F : Finset (W × C)) (R S K : ℕ) (X : Finset W) (Y : Finset C) : Prop where
  words_le : X.card ≤ R
  cols_le : Y.card ≤ S
  correctable : ∀ w, w ∉ X → (rem F Y w).card ≤ 1
  budget : (eccWords F X Y).card ≤ K

theorem mem_bits {F : Finset (W × C)} {w : W} {c : C} : c ∈ bits F w ↔ (w, c) ∈ F := by
  unfold bits
  constructor
  · intro h
    obtain ⟨p, hp, rfl⟩ := Finset.mem_image.mp h
    obtain ⟨hpF, rfl⟩ := Finset.mem_filter.mp hp
    exact hpF
  · intro h
    exact Finset.mem_image.mpr ⟨(w, c), Finset.mem_filter.mpr ⟨h, rfl⟩, rfl⟩

theorem mem_colWords {F : Finset (W × C)} {w : W} {c : C} : w ∈ colWords F c ↔ (w, c) ∈ F := by
  unfold colWords
  constructor
  · intro h
    obtain ⟨p, hp, rfl⟩ := Finset.mem_image.mp h
    obtain ⟨hpF, rfl⟩ := Finset.mem_filter.mp hp
    exact hpF
  · intro h
    exact Finset.mem_image.mpr ⟨(w, c), Finset.mem_filter.mpr ⟨h, rfl⟩, rfl⟩

theorem mem_words {F : Finset (W × C)} {w : W} : w ∈ words F ↔ ∃ c, (w, c) ∈ F := by
  unfold words
  constructor
  · intro h
    obtain ⟨p, hp, rfl⟩ := Finset.mem_image.mp h
    exact ⟨p.2, hp⟩
  · rintro ⟨c, h⟩
    exact Finset.mem_image.mpr ⟨(w, c), h, rfl⟩

theorem mem_rem {F : Finset (W × C)} {Y : Finset C} {w : W} {c : C} :
    c ∈ rem F Y w ↔ (w, c) ∈ F ∧ c ∉ Y := by
  unfold rem
  rw [Finset.mem_sdiff, mem_bits]

theorem mem_eccWords {F : Finset (W × C)} {X : Finset W} {Y : Finset C} {w : W} :
    w ∈ eccWords F X Y ↔ w ∈ words F ∧ w ∉ X ∧ (rem F Y w).card = 1 := by
  unfold eccWords
  rw [Finset.mem_filter]

/-- A word outside `X` with a fault outside `Y` is counted against the budget. -/
theorem mem_eccWords_of_rem {F : Finset (W × C)} {R S K : ℕ} {X : Finset W} {Y : Finset C}
    (h : IsRepair F R S K X Y) {w : W} {c : C} (hw : w ∉ X) (hc : c ∈ rem F Y w) :
    w ∈ eccWords F X Y := by
  refine mem_eccWords.mpr ⟨mem_words.mpr ⟨c, (mem_rem.mp hc).1⟩, hw, ?_⟩
  have h1 := h.correctable w hw
  have h2 : 0 < (rem F Y w).card := Finset.card_pos.mpr ⟨c, hc⟩
  omega

end Triad
