import Triad.Exact

/-!
# Correctness of the hardness reductions (milestone L5)

`docs/04_theory.md`, section 2 (Theorem 1).  Complexity classes are not formalised; what is proved
here is that each reduction maps yes-instances to yes-instances and no-instances to no-instances.
That the maps are computable in polynomial time is evident from their definitions.

* `vc_reduction` (part c): with no spare word and an unlimited budget, repair is VERTEX COVER.
* `pad_reduction` (part a): `K` gadget words turn repair without ECC (`K = 0`, i.e. constrained
  bipartite vertex cover) into repair with budget `K`.
* `pend_reduction` (part b): a pendant fault on every word turns repair without ECC into repair
  with an unlimited budget.
-/

namespace Triad

open Finset

section VertexCover

variable {V : Type*} [DecidableEq V]

/-- One word per edge, with faults in the columns of its two end points. -/
def vcMap (E : Finset (V × V)) : Finset ((V × V) × V) :=
  E.image (fun e => (e, e.1)) ∪ E.image (fun e => (e, e.2))

theorem mem_vcMap {E : Finset (V × V)} {e : V × V} {v : V} :
    (e, v) ∈ vcMap E ↔ e ∈ E ∧ (v = e.1 ∨ v = e.2) := by
  unfold vcMap
  rw [mem_union, mem_image, mem_image]
  constructor
  · rintro (⟨a, ha, h⟩ | ⟨a, ha, h⟩)
    · obtain ⟨rfl, rfl⟩ := Prod.mk.inj h
      exact ⟨ha, Or.inl rfl⟩
    · obtain ⟨rfl, rfl⟩ := Prod.mk.inj h
      exact ⟨ha, Or.inr rfl⟩
  · rintro ⟨he, rfl | rfl⟩
    · exact Or.inl ⟨e, he, rfl⟩
    · exact Or.inr ⟨e, he, rfl⟩

/-- Theorem 1 (c): for a loopless edge set `E`, the memory `vcMap E` is repairable with no spare
word, `S` spare columns and a budget that never binds iff `E` has a vertex cover of size `S`. -/
theorem vc_reduction (E : Finset (V × V)) (hE : ∀ e ∈ E, e.1 ≠ e.2) (S K : ℕ) (hK : E.card ≤ K) :
    (∃ X Y, IsRepair (vcMap E) 0 S K X Y) ↔
      ∃ Y : Finset V, Y.card ≤ S ∧ ∀ e ∈ E, e.1 ∈ Y ∨ e.2 ∈ Y := by
  constructor
  · rintro ⟨X, Y, h⟩
    refine ⟨Y, h.cols_le, fun e he => ?_⟩
    have hX : e ∉ X := by
      have h0 : X = ∅ := card_eq_zero.mp (Nat.le_zero.mp h.words_le)
      rw [h0]
      exact notMem_empty e
    rcases branching h (hE e he) (mem_vcMap.mpr ⟨he, Or.inl rfl⟩)
      (mem_vcMap.mpr ⟨he, Or.inr rfl⟩) with h1 | h1 | h1
    · exact absurd h1 hX
    · exact Or.inl h1
    · exact Or.inr h1
  · rintro ⟨Y, hY, hcov⟩
    refine ⟨∅, Y, by simp, hY, ?_, ?_⟩
    · intro e _
      refine card_le_one_iff.mpr ?_
      intro a b ha hb
      obtain ⟨haF, haY⟩ := mem_rem.mp ha
      obtain ⟨hbF, hbY⟩ := mem_rem.mp hb
      obtain ⟨he, ha'⟩ := mem_vcMap.mp haF
      obtain ⟨_, hb'⟩ := mem_vcMap.mp hbF
      rcases hcov e he with h1 | h2
      · have ea : a = e.2 := by
          rcases ha' with h | h
          · exact absurd (h ▸ h1) haY
          · exact h
        have eb : b = e.2 := by
          rcases hb' with h | h
          · exact absurd (h ▸ h1) hbY
          · exact h
        rw [ea, eb]
      · have ea : a = e.1 := by
          rcases ha' with h | h
          · exact h
          · exact absurd (h ▸ h2) haY
        have eb : b = e.1 := by
          rcases hb' with h | h
          · exact h
          · exact absurd (h ▸ h2) hbY
        rw [ea, eb]
    · refine le_trans (card_le_card ?_) hK
      intro e he
      obtain ⟨hw, _, _⟩ := mem_eccWords.mp he
      obtain ⟨c, hc⟩ := mem_words.mp hw
      exact (mem_vcMap.mp hc).1

end VertexCover

section Padding

variable {W C : Type*} [DecidableEq W] [DecidableEq C]
variable {F : Finset (W × C)} {K : ℕ} {D : Type*} [DecidableEq D]

/-- The instance `F` plus `K` gadget words, each with one fault in a private column. -/
def pad (F : Finset (W × C)) (K : ℕ) : Finset ((W ⊕ Fin K) × (C ⊕ Fin K)) :=
  F.image (fun p => (Sum.inl p.1, Sum.inl p.2)) ∪
    univ.image (fun i : Fin K => (Sum.inr i, Sum.inr i))

theorem mem_pad_inl_inl {w : W} {c : C} :
    ((Sum.inl w, Sum.inl c) : (W ⊕ Fin K) × (C ⊕ Fin K)) ∈ pad F K ↔ (w, c) ∈ F := by
  unfold pad
  rw [mem_union, mem_image, mem_image]
  constructor
  · rintro (⟨p, hp, h⟩ | ⟨i, _, h⟩)
    · obtain ⟨h1, h2⟩ := Prod.mk.inj h
      have e1 := Sum.inl.inj h1
      have e2 := Sum.inl.inj h2
      rw [← e1, ← e2]
      exact hp
    · exact absurd (Prod.mk.inj h).1 (by simp)
  · intro h
    exact Or.inl ⟨(w, c), h, rfl⟩

theorem not_mem_pad_inl_inr {w : W} {j : Fin K} :
    ((Sum.inl w, Sum.inr j) : (W ⊕ Fin K) × (C ⊕ Fin K)) ∉ pad F K := by
  unfold pad
  rw [mem_union, mem_image, mem_image]
  rintro (⟨p, _, h⟩ | ⟨i, _, h⟩)
  · exact absurd (Prod.mk.inj h).2 (by simp)
  · exact absurd (Prod.mk.inj h).1 (by simp)

theorem mem_pad_inr {i : Fin K} {x : C ⊕ Fin K} :
    ((Sum.inr i, x) : (W ⊕ Fin K) × (C ⊕ Fin K)) ∈ pad F K ↔ x = Sum.inr i := by
  unfold pad
  rw [mem_union, mem_image, mem_image]
  constructor
  · rintro (⟨p, _, h⟩ | ⟨j, _, h⟩)
    · exact absurd (Prod.mk.inj h).1 (by simp)
    · obtain ⟨h1, h2⟩ := Prod.mk.inj h
      rw [← h2, Sum.inr.inj h1]
  · rintro rfl
    exact Or.inr ⟨i, mem_univ _, rfl⟩

/-- Faulty bits of `w` whose column is not in `Y'` (a column set of the padded instance). -/
def remL (F : Finset (W × C)) (Y' : Finset (C ⊕ D)) (w : W) : Finset C :=
  (bits F w).filter fun c => Sum.inl c ∉ Y'

theorem rem_pad_inl (Y' : Finset (C ⊕ Fin K)) (w : W) :
    rem (pad F K) Y' (Sum.inl w) = (remL F Y' w).image Sum.inl := by
  ext x
  rw [mem_rem, mem_image]
  constructor
  · rintro ⟨hF, hY⟩
    rcases x with c | j
    · exact ⟨c, mem_filter.mpr ⟨mem_bits.mpr (mem_pad_inl_inl.mp hF), hY⟩, rfl⟩
    · exact absurd hF not_mem_pad_inl_inr
  · rintro ⟨c, hc, rfl⟩
    obtain ⟨hb, hY⟩ := mem_filter.mp hc
    exact ⟨mem_pad_inl_inl.mpr (mem_bits.mp hb), hY⟩

theorem card_rem_pad_inl (Y' : Finset (C ⊕ Fin K)) (w : W) :
    (rem (pad F K) Y' (Sum.inl w)).card = (remL F Y' w).card := by
  rw [rem_pad_inl, card_image_of_injective _ Sum.inl_injective]

theorem rem_pad_inr {Y' : Finset (C ⊕ Fin K)} {i : Fin K} (hY : Sum.inr i ∉ Y') :
    rem (pad F K) Y' (Sum.inr i) = {Sum.inr i} := by
  ext x
  rw [mem_rem, mem_pad_inr, mem_singleton]
  constructor
  · rintro ⟨h, _⟩
    exact h
  · rintro rfl
    exact ⟨rfl, hY⟩

theorem card_rem_pad_inr_le (Y' : Finset (C ⊕ Fin K)) (i : Fin K) :
    (rem (pad F K) Y' (Sum.inr i)).card ≤ 1 := by
  have hsub : rem (pad F K) Y' (Sum.inr i) ⊆ {Sum.inr i} := by
    intro x hx
    exact mem_singleton.mpr (mem_pad_inr.mp (mem_rem.mp hx).1)
  simpa using card_le_card hsub

/-- Columns with at least one fault. -/
def cols (F : Finset (W × C)) : Finset C := F.image Prod.snd

/-- The columns of the original instance selected by `Y'`. -/
def colsIn (F : Finset (W × C)) (Y' : Finset (C ⊕ D)) : Finset C :=
  (cols F).filter fun c => Sum.inl c ∈ Y'

theorem rem_colsIn (Y' : Finset (C ⊕ D)) (w : W) : rem F (colsIn F Y') w = remL F Y' w := by
  ext c
  unfold remL colsIn cols
  simp only [mem_rem, mem_filter, mem_bits]
  constructor
  · rintro ⟨hF, hn⟩
    exact ⟨hF, fun h => hn ⟨mem_image.mpr ⟨(w, c), hF, rfl⟩, h⟩⟩
  · rintro ⟨hF, hn⟩
    exact ⟨hF, fun h => hn h.2⟩

theorem remL_image (Y : Finset C) (w : W) :
    remL F (Y.image (Sum.inl : C → C ⊕ D)) w = rem F Y w := by
  ext c
  unfold remL
  rw [mem_filter, mem_bits, mem_rem]
  constructor
  · rintro ⟨hF, hn⟩
    exact ⟨hF, fun hc => hn (mem_image_of_mem _ hc)⟩
  · rintro ⟨hF, hY⟩
    refine ⟨hF, fun h => ?_⟩
    obtain ⟨d, hd, e⟩ := mem_image.mp h
    exact hY (Sum.inl.inj e ▸ hd)

/-- Theorem 1 (a), easy direction: a repair without ECC gives a repair of the padded instance in
which exactly the gadgets rely on the code. -/
theorem pad_of_repair {R S : ℕ} {X : Finset W} {Y : Finset C} (h : IsRepair F R S 0 X Y) :
    IsRepair (pad F K) R S K (X.image Sum.inl) (Y.image Sum.inl) where
  words_le := le_trans card_image_le h.words_le
  cols_le := le_trans card_image_le h.cols_le
  correctable := by
    intro w' hw'
    rcases w' with w | i
    · rw [card_rem_pad_inl, remL_image]
      exact h.correctable w fun hw => hw' (mem_image_of_mem _ hw)
    · exact card_rem_pad_inr_le _ i
  budget := by
    have hsub : eccWords (pad F K) (X.image Sum.inl) (Y.image Sum.inl) ⊆
        univ.image (Sum.inr : Fin K → W ⊕ Fin K) := by
      intro w' hw'
      obtain ⟨_, hX, hcard⟩ := mem_eccWords.mp hw'
      rcases w' with w | i
      · exfalso
        rw [card_rem_pad_inl, remL_image] at hcard
        have hwX : w ∉ X := fun hw => hX (mem_image_of_mem _ hw)
        have hpos : 0 < (rem F Y w).card := by omega
        have hmem : w ∈ eccWords F X Y :=
          mem_eccWords.mpr ⟨mem_words_of_rem_pos hpos, hwX, hcard⟩
        have h1 := h.budget
        have h2 : 0 < (eccWords F X Y).card := card_pos.mpr ⟨w, hmem⟩
        omega
      · exact mem_image_of_mem _ (mem_univ i)
    have h1 := card_le_card hsub
    have h2 : (univ.image (Sum.inr : Fin K → W ⊕ Fin K)).card ≤ K := by
      simpa using (card_image_le : (univ.image (Sum.inr : Fin K → W ⊕ Fin K)).card ≤ _)
    omega

/-- Theorem 1 (a), exchange direction: from a repair of the padded instance, the spares spent on
gadgets are moved onto the original words that rely on the code. -/
theorem repair_of_pad {R S : ℕ} {X' : Finset (W ⊕ Fin K)} {Y' : Finset (C ⊕ Fin K)}
    (h : IsRepair (pad F K) R S K X' Y') : ∃ X Y, IsRepair F R S 0 X Y := by
  classical
  -- the parts of the repair on the original instance and on the gadgets
  set X0 : Finset W := (words F).filter fun w => Sum.inl w ∈ X' with hX0
  set Y0 : Finset C := colsIn F Y' with hY0
  set Xg : Finset (Fin K) := univ.filter fun i => (Sum.inr i : W ⊕ Fin K) ∈ X' with hXg
  set Yg : Finset (Fin K) := univ.filter fun i => (Sum.inr i : C ⊕ Fin K) ∈ Y' with hYg
  -- gadgets that rely on the code, original words that rely on the code
  set Ge : Finset (Fin K) :=
    univ.filter fun i => (Sum.inr i : W ⊕ Fin K) ∉ X' ∧ (Sum.inr i : C ⊕ Fin K) ∉ Y' with hGe
  set E0 : Finset W :=
    (words F).filter fun w => Sum.inl w ∉ X' ∧ (remL F Y' w).card = 1 with hE0
  have cX : X0.card + Xg.card ≤ R := by
    have hsub : X0.disjSum Xg ⊆ X' := by
      intro x hx
      rcases mem_disjSum.mp hx with ⟨a, ha, rfl⟩ | ⟨b, hb, rfl⟩
      · exact (mem_filter.mp ha).2
      · exact (mem_filter.mp hb).2
    have h1 := card_le_card hsub
    rw [card_disjSum] at h1
    have h2 := h.words_le
    omega
  have cY : Y0.card + Yg.card ≤ S := by
    have hsub : Y0.disjSum Yg ⊆ Y' := by
      intro x hx
      rcases mem_disjSum.mp hx with ⟨a, ha, rfl⟩ | ⟨b, hb, rfl⟩
      · exact (mem_filter.mp ha).2
      · exact (mem_filter.mp hb).2
    have h1 := card_le_card hsub
    rw [card_disjSum] at h1
    have h2 := h.cols_le
    omega
  have cE : E0.card + Ge.card ≤ K := by
    have hsub : E0.disjSum Ge ⊆ eccWords (pad F K) X' Y' := by
      intro x hx
      rcases mem_disjSum.mp hx with ⟨w, hw, rfl⟩ | ⟨i, hi, rfl⟩
      · obtain ⟨hwords, hwX, hcard⟩ := mem_filter.mp hw
        obtain ⟨c, hc⟩ := mem_words.mp hwords
        refine mem_eccWords.mpr ⟨mem_words.mpr ⟨Sum.inl c, mem_pad_inl_inl.mpr hc⟩, hwX, ?_⟩
        rw [card_rem_pad_inl]
        exact hcard
      · obtain ⟨hiX, hiY⟩ := (mem_filter.mp hi).2
        refine mem_eccWords.mpr ⟨mem_words.mpr ⟨Sum.inr i, mem_pad_inr.mpr rfl⟩, hiX, ?_⟩
        rw [rem_pad_inr hiY]
        exact card_singleton _
    have h1 := card_le_card hsub
    rw [card_disjSum] at h1
    have h2 := h.budget
    omega
  have cG : K ≤ Ge.card + Xg.card + Yg.card := by
    have hsub : (univ : Finset (Fin K)) ⊆ Ge ∪ Xg ∪ Yg := by
      intro i _
      by_cases h1 : (Sum.inr i : W ⊕ Fin K) ∈ X'
      · exact mem_union_left _ (mem_union_right _ (mem_filter.mpr ⟨mem_univ _, h1⟩))
      · by_cases h2 : (Sum.inr i : C ⊕ Fin K) ∈ Y'
        · exact mem_union_right _ (mem_filter.mpr ⟨mem_univ _, h2⟩)
        · exact mem_union_left _ (mem_union_left _ (mem_filter.mpr ⟨mem_univ _, h1, h2⟩))
    have h1 := card_le_card hsub
    have h2 := card_union_le (Ge ∪ Xg) Yg
    have h3 := card_union_le Ge Xg
    simp only [card_univ, Fintype.card_fin] at h1
    omega
  -- spare words freed from gadgets go to `A`, spare columns to the fault columns of `B`
  obtain ⟨A, hAsub, hAcard⟩ := exists_subset_card_eq (min_le_left E0.card Xg.card)
  set B : Finset W := E0 \ A with hB
  have cB : B.card ≤ Yg.card := by
    have h1 : B.card + A.card = E0.card := card_sdiff_add_card_eq_card hAsub
    have h2 := min_le_right E0.card Xg.card
    omega
  have hone : ∀ w ∈ B, (rem F Y0 w).card ≤ 1 := by
    intro w hw
    have hw0 := (mem_filter.mp (mem_sdiff.mp hw).1).2.2
    rw [hY0, rem_colsIn]
    omega
  have hclean : ∀ w, w ∉ X0 ∪ A → rem F (Y0 ∪ B.biUnion fun w => rem F Y0 w) w = ∅ := by
    intro w hw
    refine eq_empty_of_forall_notMem fun c hc => ?_
    obtain ⟨hF, hcY⟩ := mem_rem.mp hc
    have hwords : w ∈ words F := mem_words.mpr ⟨c, hF⟩
    have hwX' : (Sum.inl w : W ⊕ Fin K) ∉ X' := fun hx =>
      hw (mem_union_left _ (mem_filter.mpr ⟨hwords, hx⟩))
    have hc0 : c ∈ rem F Y0 w := mem_rem.mpr ⟨hF, fun hy => hcY (mem_union_left _ hy)⟩
    have h1 := h.correctable (Sum.inl w) hwX'
    rw [card_rem_pad_inl, ← rem_colsIn, ← hY0] at h1
    have h2 : 0 < (rem F Y0 w).card := card_pos.mpr ⟨c, hc0⟩
    have hwE : w ∈ E0 := by
      refine mem_filter.mpr ⟨hwords, hwX', ?_⟩
      rw [← rem_colsIn, ← hY0]
      omega
    have hwB : w ∈ B := mem_sdiff.mpr ⟨hwE, fun ha => hw (mem_union_right _ ha)⟩
    exact hcY (mem_union_right _ (mem_biUnion.mpr ⟨w, hwB, hc0⟩))
  refine ⟨X0 ∪ A, Y0 ∪ B.biUnion fun w => rem F Y0 w, ?_, ?_, ?_, ?_⟩
  · have h1 := card_union_le X0 A
    have h2 := min_le_right E0.card Xg.card
    omega
  · have h1 := card_union_le Y0 (B.biUnion fun w => rem F Y0 w)
    have h2 : (B.biUnion fun w => rem F Y0 w).card ≤ B.card := by
      calc (B.biUnion fun w => rem F Y0 w).card ≤ ∑ w ∈ B, (rem F Y0 w).card := card_biUnion_le
        _ ≤ B.card • 1 := sum_le_card_nsmul _ _ _ hone
        _ = B.card := by simp
    omega
  · intro w hw
    rw [hclean w hw]
    simp
  · refine Nat.le_zero.mpr (card_eq_zero.mpr (eq_empty_of_forall_notMem fun w hw => ?_))
    obtain ⟨_, hwX, hcard⟩ := mem_eccWords.mp hw
    rw [hclean w hwX] at hcard
    simp at hcard

/-- Theorem 1 (a): for every `K`, repair without ECC reduces to repair with budget `K`. -/
theorem pad_reduction (F : Finset (W × C)) (R S K : ℕ) :
    (∃ X Y, IsRepair F R S 0 X Y) ↔ ∃ X' Y', IsRepair (pad F K) R S K X' Y' := by
  constructor
  · rintro ⟨X, Y, h⟩
    exact ⟨_, _, pad_of_repair h⟩
  · rintro ⟨X', Y', h⟩
    exact repair_of_pad h

end Padding

section Pendant

variable {W C : Type*} [DecidableEq W] [DecidableEq C]
variable {F : Finset (W × C)}

/-- The instance `F` plus, for every faulty word, one more fault in a private column. -/
def pend (F : Finset (W × C)) : Finset (W × (C ⊕ W)) :=
  F.image (fun p => (p.1, Sum.inl p.2)) ∪ (words F).image (fun w => (w, Sum.inr w))

theorem mem_pend_inl {w : W} {c : C} : ((w, Sum.inl c) : W × (C ⊕ W)) ∈ pend F ↔ (w, c) ∈ F := by
  unfold pend
  rw [mem_union, mem_image, mem_image]
  constructor
  · rintro (⟨p, hp, h⟩ | ⟨v, _, h⟩)
    · obtain ⟨h1, h2⟩ := Prod.mk.inj h
      have e2 := Sum.inl.inj h2
      rw [← h1, ← e2]
      exact hp
    · exact absurd (Prod.mk.inj h).2 (by simp)
  · intro h
    exact Or.inl ⟨(w, c), h, rfl⟩

theorem mem_pend_inr {w v : W} :
    ((w, Sum.inr v) : W × (C ⊕ W)) ∈ pend F ↔ v = w ∧ w ∈ words F := by
  unfold pend
  rw [mem_union, mem_image, mem_image]
  constructor
  · rintro (⟨p, _, h⟩ | ⟨u, hu, h⟩)
    · exact absurd (Prod.mk.inj h).2 (by simp)
    · obtain ⟨h1, h2⟩ := Prod.mk.inj h
      have e2 := Sum.inr.inj h2
      rw [← e2, ← h1]
      exact ⟨rfl, hu⟩
  · rintro ⟨rfl, hw⟩
    exact Or.inr ⟨v, hw, rfl⟩

theorem words_pend_subset : words (pend F) ⊆ words F := by
  intro w hw
  obtain ⟨x, hx⟩ := mem_words.mp hw
  rcases x with c | v
  · exact mem_words.mpr ⟨c, mem_pend_inl.mp hx⟩
  · exact (mem_pend_inr.mp hx).2

theorem image_remL_subset (Y' : Finset (C ⊕ W)) (w : W) :
    (remL F Y' w).image Sum.inl ⊆ rem (pend F) Y' w := by
  intro x hx
  obtain ⟨c, hc, rfl⟩ := mem_image.mp hx
  obtain ⟨hb, hY⟩ := mem_filter.mp hc
  exact mem_rem.mpr ⟨mem_pend_inl.mpr (mem_bits.mp hb), hY⟩

theorem card_remL_le (Y' : Finset (C ⊕ W)) (w : W) :
    (remL F Y' w).card ≤ (rem (pend F) Y' w).card := by
  have h := card_le_card (image_remL_subset (F := F) Y' w)
  rwa [card_image_of_injective _ Sum.inl_injective] at h

/-- Theorem 1 (b), easy direction: a repair without ECC leaves only the pendant fault on every
word that keeps a fault. -/
theorem pend_of_repair {R S K : ℕ} {X : Finset W} {Y : Finset C} (h : IsRepair F R S 0 X Y)
    (hK : (words F).card ≤ K) : IsRepair (pend F) R S K X (Y.image Sum.inl) where
  words_le := h.words_le
  cols_le := le_trans card_image_le h.cols_le
  correctable := by
    intro w hw
    have hsub : rem (pend F) (Y.image Sum.inl) w ⊆ {Sum.inr w} := by
      intro x hx
      obtain ⟨hF, hY⟩ := mem_rem.mp hx
      rcases x with c | v
      · exfalso
        have hc : c ∈ rem F Y w :=
          mem_rem.mpr ⟨mem_pend_inl.mp hF, fun hcY => hY (mem_image_of_mem _ hcY)⟩
        have hmem := mem_eccWords_of_rem h hw hc
        have h1 := h.budget
        have h2 : 0 < (eccWords F X Y).card := card_pos.mpr ⟨w, hmem⟩
        omega
      · rw [(mem_pend_inr.mp hF).1]
        exact mem_singleton_self _
    simpa using card_le_card hsub
  budget := by
    refine le_trans (card_le_card ?_) hK
    intro w hw
    exact words_pend_subset (mem_eccWords.mp hw).1

/-- Theorem 1 (b), exchange direction: a replaced pendant column is exchanged for the column of
the other fault the word still has. -/
theorem repair_of_pend {R S K : ℕ} {X : Finset W} {Y' : Finset (C ⊕ W)}
    (h : IsRepair (pend F) R S K X Y') : ∃ Y, IsRepair F R S 0 X Y := by
  classical
  set Y0 : Finset C := colsIn F Y' with hY0
  set Pw : Finset W := (words F).filter fun w => w ∉ X ∧ (Sum.inr w : C ⊕ W) ∈ Y' with hPw
  have cY : Y0.card + Pw.card ≤ S := by
    have hsub : Y0.disjSum Pw ⊆ Y' := by
      intro x hx
      rcases mem_disjSum.mp hx with ⟨a, ha, rfl⟩ | ⟨b, hb, rfl⟩
      · exact (mem_filter.mp ha).2
      · exact (mem_filter.mp hb).2.2
    have h1 := card_le_card hsub
    rw [card_disjSum] at h1
    have h2 := h.cols_le
    omega
  have hone : ∀ w ∈ Pw, (rem F Y0 w).card ≤ 1 := by
    intro w hw
    have hwX := (mem_filter.mp hw).2.1
    rw [hY0, rem_colsIn]
    exact le_trans (card_remL_le Y' w) (h.correctable w hwX)
  have hclean : ∀ w, w ∉ X → rem F (Y0 ∪ Pw.biUnion fun w => rem F Y0 w) w = ∅ := by
    intro w hw
    refine eq_empty_of_forall_notMem fun c hc => ?_
    obtain ⟨hF, hcY⟩ := mem_rem.mp hc
    have hwords : w ∈ words F := mem_words.mpr ⟨c, hF⟩
    have hc0 : c ∈ rem F Y0 w := mem_rem.mpr ⟨hF, fun hy => hcY (mem_union_left _ hy)⟩
    by_cases hp : (Sum.inr w : C ⊕ W) ∈ Y'
    · have hwP : w ∈ Pw := mem_filter.mpr ⟨hwords, hw, hp⟩
      exact hcY (mem_union_right _ (mem_biUnion.mpr ⟨w, hwP, hc0⟩))
    · have hcL : c ∈ remL F Y' w := by rw [← rem_colsIn, ← hY0]; exact hc0
      have h1 : (Sum.inl c : C ⊕ W) ∈ rem (pend F) Y' w :=
        image_remL_subset Y' w (mem_image_of_mem _ hcL)
      have h2 : (Sum.inr w : C ⊕ W) ∈ rem (pend F) Y' w :=
        mem_rem.mpr ⟨mem_pend_inr.mpr ⟨rfl, hwords⟩, hp⟩
      have h3 := card_le_one_iff.mp (h.correctable w hw) h1 h2
      simp at h3
  refine ⟨Y0 ∪ Pw.biUnion fun w => rem F Y0 w, h.words_le, ?_, ?_, ?_⟩
  · have h1 := card_union_le Y0 (Pw.biUnion fun w => rem F Y0 w)
    have h2 : (Pw.biUnion fun w => rem F Y0 w).card ≤ Pw.card := by
      calc (Pw.biUnion fun w => rem F Y0 w).card ≤ ∑ w ∈ Pw, (rem F Y0 w).card := card_biUnion_le
        _ ≤ Pw.card • 1 := sum_le_card_nsmul _ _ _ hone
        _ = Pw.card := by simp
    omega
  · intro w hw
    rw [hclean w hw]
    simp
  · refine Nat.le_zero.mpr (card_eq_zero.mpr (eq_empty_of_forall_notMem fun w hw => ?_))
    obtain ⟨_, hwX, hcard⟩ := mem_eccWords.mp hw
    rw [hclean w hwX] at hcard
    simp at hcard

/-- Theorem 1 (b): repair without ECC reduces to repair with a budget that never binds. -/
theorem pend_reduction (F : Finset (W × C)) (R S K : ℕ) (hK : (words F).card ≤ K) :
    (∃ X Y, IsRepair F R S 0 X Y) ↔ ∃ X Y', IsRepair (pend F) R S K X Y' := by
  constructor
  · rintro ⟨X, Y, h⟩
    exact ⟨X, _, pend_of_repair h hK⟩
  · rintro ⟨X, Y', h⟩
    obtain ⟨Y, hY⟩ := repair_of_pend h
    exact ⟨X, Y, hY⟩

end Pendant

end Triad
