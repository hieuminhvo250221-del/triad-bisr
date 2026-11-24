import Triad

/-! Axiom audit: `lake env lean Audit.lean` must not print `sorryAx` (see `lean/check.sh`). -/

#print axioms Triad.col_must_repair
#print axioms Triad.word_must_repair
#print axioms Triad.word_must_repair_zero
#print axioms Triad.kernel_bound
#print axioms Triad.IsRepair.delCol
#print axioms Triad.IsRepair.of_delCol
#print axioms Triad.IsRepair.delWord
#print axioms Triad.IsRepair.of_delWord
#print axioms Triad.Tight.bound_attained
#print axioms Triad.branching
#print axioms Triad.repairable_iff_enum
#print axioms Triad.min_ecc_eq_enum
#print axioms Triad.exists_leaf
#print axioms Triad.Leaf.card_le
#print axioms Triad.eccWords_extend
#print axioms Triad.prepairable_iff
#print axioms Triad.vc_reduction
#print axioms Triad.pad_reduction
#print axioms Triad.pend_reduction
