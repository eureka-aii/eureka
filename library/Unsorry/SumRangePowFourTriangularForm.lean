import Mathlib.Algebra.BigOperators.Intervals
import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.LinearCombination
import Eureka.SumRangePowFourClosedForm

/-!
# Sum of fourth powers in triangular form

We re-express the closed form for `∑ i ∈ range (n+1), i^4` (proved over `ℤ` in
`Eureka.SumRangePowFourClosedForm`) using the triangular number
`∑ i ∈ range (n+1), i`, working entirely over `ℕ`.
-/

theorem sum_range_pow_four_triangular_form (n : ℕ) : 15 * ∑ i ∈ Finset.range (n + 1), i ^ 4 = (∑ i ∈ Finset.range (n + 1), i) * (2 * n + 1) * (3 * n ^ 2 + 3 * n - 1) := by
  rcases n with _ | m
  · simp
  · set N := m + 1 with hN
    have hpos : 1 ≤ 3 * N ^ 2 + 3 * N := by nlinarith [Nat.zero_le m]
    have key := sum_range_pow_four_closed N
    have gauss : (∑ i ∈ Finset.range (N + 1), i) * 2 = (N + 1) * N := by
      rw [Finset.sum_range_id_mul_two, Nat.add_sub_cancel]
    have gaussZ : (∑ i ∈ Finset.range (N + 1), (i : ℤ)) * 2 = ((N : ℤ) + 1) * N := by
      have h : (((∑ i ∈ Finset.range (N + 1), i) * 2 : ℕ) : ℤ) = (((N + 1) * N : ℕ) : ℤ) := by
        rw [gauss]
      push_cast at h
      linear_combination h
    apply Nat.eq_of_mul_eq_mul_left (show 0 < 2 by norm_num)
    have cast_eq : (((2 * (15 * ∑ i ∈ Finset.range (N + 1), i ^ 4)) : ℕ) : ℤ)
        = (((2 * ((∑ i ∈ Finset.range (N + 1), i) * (2 * N + 1) * (3 * N ^ 2 + 3 * N - 1))) : ℕ) : ℤ) := by
      push_cast [Nat.cast_sub hpos]
      linear_combination key - (2 * (N : ℤ) + 1) * (3 * (N : ℤ) ^ 2 + 3 * (N : ℤ) - 1) * gaussZ
    exact_mod_cast cast_eq
