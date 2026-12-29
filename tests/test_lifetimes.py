import unittest
from pathlib import Path

from nova.lifetime import (
    LOAD_ORDERINGS,
    RMW_ORDERINGS,
    SCALAR_LAYOUTS,
    STORE_ORDERINGS,
    AliasingMode,
    AllocationKind,
    AtomicOrdering,
    BorrowState,
    Layout,
    LifetimeState,
    MemoryContractError,
    UnsafeBoundary,
    ValueCategory,
    begin_immutable_borrow,
    begin_mutable_borrow,
    can_drop,
    can_move,
    can_read,
    can_write,
    check_atomic_ordering,
    check_drop,
    check_move,
    check_read,
    check_write,
    contract_summary,
    drop_value,
    end_immutable_borrow,
    end_mutable_borrow,
    layout_for_scalar,
    move_value,
    validate_allocation,
    validate_atomic_access,
    validate_layout,
    validate_unsafe_boundary,
)


ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "design" / "memory-safety-contract.md"


class MemorySafetyContractDocTest(unittest.TestCase):
    def test_doc_exists_and_covers_required_topics(self):
        self.assertTrue(DOC.exists(), "U3-2 memory safety contract doc must exist")
        text = DOC.read_text(encoding="utf-8")
        lower = text.lower()
        for needle in [
            "lifetime",
            "allocation",
            "layout",
            "aliasing",
            "atomic",
            "unsafe",
            "d-u3-1",
            "deterministic",
            "fail closed",
        ]:
            with self.subTest(needle=needle):
                self.assertIn(needle, lower)

    def test_doc_contains_required_sections(self):
        text = DOC.read_text(encoding="utf-8")
        for section in [
            "## 3. Lifetimes",
            "## 4. Allocation",
            "## 5. Layout",
            "## 6. Aliasing",
            "## 7. Atomics",
            "## 8. Unsafe boundaries",
            "## 9. Executable model",
            "## 10. Limits / not implemented",
        ]:
            with self.subTest(section=section):
                self.assertIn(section, text)

    def test_doc_disambiguates_control_flow_regions(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("core.region.if", text)
        self.assertIn("control-flow", text.lower())


class LifetimeModelTest(unittest.TestCase):
    def test_borrow_counts_reject_bool_and_float_values(self):
        for immutable, mutable in ((True, 0), (0, False), (1.0, 0), (0, 1.0)):
            with self.subTest(immutable=immutable, mutable=mutable), self.assertRaisesRegex(
                ValueError, "plain integers"
            ):
                BorrowState(immutable, mutable)

    def test_contract_summary_names_required_categories(self):
        summary = contract_summary()
        self.assertEqual(summary["decision"], "D-U3-1")
        self.assertIn("scalar_copy", summary["value_categories"])
        self.assertIn("resource_handle", summary["value_categories"])
        self.assertIn("region_arena", summary["allocation_kinds"])
        self.assertIn("mutable_unique", summary["aliasing_modes"])
        self.assertIn("seq_cst", summary["atomic_orderings"])
        self.assertIn("foreign_call", summary["unsafe_boundaries"])

    def test_scalar_layouts_are_explicit_and_aligned(self):
        for name in ["bool", "i32", "u64", "f64", "resource_handle"]:
            layout = layout_for_scalar(name)
            self.assertEqual(layout.name, name)
            self.assertGreater(layout.align_bytes, 0)
            self.assertEqual(layout.size_bytes % layout.align_bytes, 0)
            validate_layout(layout)
        self.assertEqual(SCALAR_LAYOUTS["i32"].size_bytes, 4)
        self.assertEqual(SCALAR_LAYOUTS["u64"].align_bytes, 8)

    def test_invalid_layout_is_rejected(self):
        with self.assertRaises(ValueError):
            Layout("bad", 3, 4, False)  # not multiple of align
        with self.assertRaises(ValueError):
            Layout("bad", 4, 3, False)  # align not power of two
        with self.assertRaises(MemoryContractError):
            layout_for_scalar("nope")

    def test_immutable_borrows_can_coexist(self):
        state = LifetimeState.LIVE
        borrows = BorrowState()
        state, borrows = begin_immutable_borrow(state, borrows)
        state, borrows = begin_immutable_borrow(state, borrows)
        self.assertEqual(state, LifetimeState.BORROWED_IMMUTABLE)
        self.assertEqual(borrows.immutable_borrows, 2)
        self.assertTrue(can_read(state))
        self.assertFalse(can_write(state))  # immutable borrows forbid writes
        self.assertFalse(can_move(state))
        self.assertFalse(can_drop(state))
        state, borrows = end_immutable_borrow(state, borrows)
        self.assertEqual(state, LifetimeState.BORROWED_IMMUTABLE)
        state, borrows = end_immutable_borrow(state, borrows)
        self.assertEqual(state, LifetimeState.LIVE)
        self.assertEqual(borrows, BorrowState())

    def test_borrow_transitions_reject_inconsistent_state_and_counts(self):
        with self.assertRaises(MemoryContractError):
            begin_immutable_borrow(LifetimeState.LIVE, BorrowState(1, 0))
        with self.assertRaises(MemoryContractError):
            begin_mutable_borrow(LifetimeState.BORROWED_IMMUTABLE, BorrowState())
        with self.assertRaises(MemoryContractError):
            move_value(LifetimeState.BORROWED_MUTABLE, BorrowState())

    def test_end_immutable_borrow_cannot_resurrect_moved_or_dropped_value(self):
        for state in (LifetimeState.MOVED, LifetimeState.DROPPED, LifetimeState.LIVE):
            with self.subTest(state=state), self.assertRaises(MemoryContractError):
                end_immutable_borrow(state, BorrowState(1, 0))

    def test_end_mutable_borrow_requires_matching_mutable_borrow_state(self):
        for state in (
            LifetimeState.LIVE,
            LifetimeState.BORROWED_IMMUTABLE,
            LifetimeState.MOVED,
            LifetimeState.DROPPED,
        ):
            with self.subTest(state=state), self.assertRaises(MemoryContractError):
                end_mutable_borrow(state, BorrowState(0, 1))

    def test_mutable_borrow_is_unique(self):
        state, borrows = begin_mutable_borrow(LifetimeState.LIVE, BorrowState())
        self.assertEqual(state, LifetimeState.BORROWED_MUTABLE)
        with self.assertRaises(MemoryContractError):
            begin_immutable_borrow(state, borrows)
        with self.assertRaises(MemoryContractError):
            begin_mutable_borrow(state, borrows)
        state, borrows = end_mutable_borrow(state, borrows)
        self.assertEqual(state, LifetimeState.LIVE)

    def test_cannot_borrow_moved_or_dropped(self):
        moved, moved_b = move_value(LifetimeState.LIVE, BorrowState())
        self.assertEqual(moved, LifetimeState.MOVED)
        with self.assertRaises(MemoryContractError):
            begin_immutable_borrow(moved, moved_b)
        with self.assertRaises(MemoryContractError):
            begin_mutable_borrow(moved, moved_b)

        dropped, dropped_b = drop_value(LifetimeState.LIVE, BorrowState())
        self.assertEqual(dropped, LifetimeState.DROPPED)
        with self.assertRaises(MemoryContractError):
            begin_immutable_borrow(dropped, dropped_b)

    def test_move_and_drop_are_fail_closed(self):
        with self.assertRaises(MemoryContractError):
            check_move(LifetimeState.MOVED)
        with self.assertRaises(MemoryContractError):
            check_move(LifetimeState.DROPPED)
        with self.assertRaises(MemoryContractError):
            check_drop(LifetimeState.DROPPED)
        with self.assertRaises(MemoryContractError):
            check_drop(LifetimeState.MOVED)

        state, borrows = begin_immutable_borrow(LifetimeState.LIVE, BorrowState())
        with self.assertRaises(MemoryContractError):
            move_value(state, borrows)
        with self.assertRaises(MemoryContractError):
            drop_value(state, borrows)

    def test_use_after_move_or_drop_rejected(self):
        moved, _ = move_value(LifetimeState.LIVE, BorrowState())
        with self.assertRaises(MemoryContractError):
            check_read(moved)
        with self.assertRaises(MemoryContractError):
            check_write(moved)
        dropped, _ = drop_value(LifetimeState.LIVE, BorrowState())
        with self.assertRaises(MemoryContractError):
            check_read(dropped)
        with self.assertRaises(MemoryContractError):
            check_write(dropped)


class AtomicsModelTest(unittest.TestCase):
    def test_atomic_ordering_rules(self):
        check_atomic_ordering("load", AtomicOrdering.ACQUIRE)
        check_atomic_ordering("store", AtomicOrdering.RELEASE)
        check_atomic_ordering("rmw", AtomicOrdering.ACQ_REL)
        with self.assertRaises(MemoryContractError):
            check_atomic_ordering("load", AtomicOrdering.RELEASE)
        with self.assertRaises(MemoryContractError):
            check_atomic_ordering("store", AtomicOrdering.ACQUIRE)
        with self.assertRaises(MemoryContractError):
            check_atomic_ordering("badop", AtomicOrdering.SEQ_CST)

    def test_atomic_access_requires_atomic_target_for_shared_mutation(self):
        validate_atomic_access(
            shared=True, ordering=AtomicOrdering.SEQ_CST, op="rmw", target_is_atomic=True
        )
        with self.assertRaises(MemoryContractError):
            validate_atomic_access(
                shared=True, ordering=AtomicOrdering.SEQ_CST, op="store", target_is_atomic=False
            )
        with self.assertRaises(MemoryContractError):
            validate_atomic_access(
                shared=False, ordering=AtomicOrdering.RELAXED, op="load", target_is_atomic=False
            )

    def test_ordering_sets_match_contract(self):
        self.assertEqual({o.value for o in LOAD_ORDERINGS}, {"relaxed", "acquire", "seq_cst"})
        self.assertEqual({o.value for o in STORE_ORDERINGS}, {"relaxed", "release", "seq_cst"})
        self.assertEqual({o.value for o in RMW_ORDERINGS}, {"relaxed", "acquire", "release", "acq_rel", "seq_cst"})


class AllocationAndUnsafeTest(unittest.TestCase):
    def test_allocation_contract(self):
        validate_allocation(AllocationKind.VALUE, capability_gated=False, deterministic_release=True)
        validate_allocation(
            AllocationKind.REGION_ARENA,
            capability_gated=False,
            deterministic_release=True,
            region_scoped=True,
        )
        validate_allocation(
            AllocationKind.SHARED_RC,
            capability_gated=False,
            deterministic_release=True,
            acyclic_proof=True,
        )
        validate_allocation(
            AllocationKind.HOST_RESOURCE,
            capability_gated=True,
            deterministic_release=True,
        )

        with self.assertRaises(MemoryContractError):
            validate_allocation(AllocationKind.HOST_RESOURCE, capability_gated=False, deterministic_release=True)
        with self.assertRaises(MemoryContractError):
            validate_allocation(AllocationKind.REGION_ARENA, capability_gated=False, deterministic_release=True, region_scoped=False)
        with self.assertRaises(MemoryContractError):
            validate_allocation(AllocationKind.SHARED_RC, capability_gated=False, deterministic_release=True, acyclic_proof=False)
        with self.assertRaises(MemoryContractError):
            validate_allocation(AllocationKind.VALUE, capability_gated=False, deterministic_release=False)

    def test_unsafe_boundary_requires_audit_and_preconditions(self):
        validate_unsafe_boundary(
            UnsafeBoundary.FOREIGN_CALL,
            preconditions={
                "declared_ffi_signature": True,
                "capability_checked": True,
                "input_layout_validated": True,
                "error_mapping_defined": True,
            },
            audited=True,
        )
        with self.assertRaises(MemoryContractError):
            validate_unsafe_boundary(
                UnsafeBoundary.FOREIGN_CALL,
                preconditions={"declared_ffi_signature": True},
                audited=True,
            )
        with self.assertRaises(MemoryContractError):
            validate_unsafe_boundary(
                UnsafeBoundary.RAW_POINTER,
                preconditions={
                    "pointer_non_null_or_option_checked": True,
                    "target_live": True,
                    "bounds_known": True,
                    "alignment_verified": True,
                    "aliasing_rule_satisfied": True,
                },
                audited=False,
            )

    def test_every_unsafe_boundary_has_preflight(self):
        summary = contract_summary()
        self.assertEqual(set(summary["unsafe_boundaries"]), set(summary["unsafe_preflight"].keys()))
        for boundary in UnsafeBoundary:
            reqs = summary["unsafe_preflight"][boundary.value]
            self.assertTrue(reqs)
            # all-false preconditions must fail closed
            with self.assertRaises(MemoryContractError):
                validate_unsafe_boundary(boundary, preconditions={}, audited=True)


class ContractSurfaceTest(unittest.TestCase):
    def test_categories_cover_u3_2_scope(self):
        cats = {c.value for c in ValueCategory}
        self.assertEqual(
            cats,
            {
                "scalar_copy",
                "owned_value",
                "borrowed_immutable",
                "borrowed_mutable",
                "region_handle",
                "shared_rc",
                "resource_handle",
            },
        )
        states = {s.value for s in LifetimeState}
        self.assertEqual(states, {"live", "borrowed_immutable", "borrowed_mutable", "moved", "dropped"})
        self.assertIn(AliasingMode.UNSAFE_RAW, AliasingMode)
        self.assertIn(AllocationKind.HOST_RESOURCE, AllocationKind)


if __name__ == "__main__":
    unittest.main()

