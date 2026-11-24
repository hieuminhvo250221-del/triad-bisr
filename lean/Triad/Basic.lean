import Mathlib.Data.Finset.Card

/-!
# TRIAD: basic objects

Starting point of the mechanisation planned in `docs/00_plan.md` (phase 2, milestones L1-L5).
Nothing here is a claimed result yet; it checks that the toolchain and Mathlib work.
-/

namespace Triad

/-- A fault map: the set of faulty (word, bit) cells. -/
abbrev FaultMap := Finset (ℕ × ℕ)

/-- The faulty cells of word `w`. -/
def wordFaults (F : FaultMap) (w : ℕ) : Finset (ℕ × ℕ) := F.filter (fun c => c.1 = w)

theorem wordFaults_subset (F : FaultMap) (w : ℕ) : wordFaults F w ⊆ F :=
  Finset.filter_subset _ _

theorem card_wordFaults_le (F : FaultMap) (w : ℕ) : (wordFaults F w).card ≤ F.card :=
  Finset.card_le_card (wordFaults_subset F w)

end Triad
