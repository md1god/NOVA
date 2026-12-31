import copy
import hashlib
import json
import unittest

from nova.agent_protocol import canonical_json_bytes
from nova.agents.governance import (
    GRANT_FORMAT,
    HANDOFF_FORMAT,
    HANDOFF_REPORT_FORMAT,
    HandoffLog,
    authorize,
    governance_summary,
    handoff_transitions,
    is_protected_branch,
    list_roles,
    make_grant,
    make_handoff,
    role_actions,
    task_branch,
    validate_branch,
    validate_grant,
    validate_handoff,
    verify_handoff_chain,
)
from nova.errors import ErrorCategory, ErrorCode, NovaError

TASK = "U14-4"
OTHER_TASK = "U14-5"
BASE = "1" * 40
HEAD2 = "2" * 40
HEAD3 = "3" * 40
HEAD4 = "4" * 40
DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


def grants(task=TASK):
    return {
        "planner": make_grant(
            "planner-1", "planner", task,
            ["read", "propose", "handoff"], ["src/", "docs/", "tests/"],
        ),
        "implementer": make_grant(
            "impl-1", "implementer", task,
            ["read", "propose", "write", "test", "handoff"], ["src/nova/", "tests/", "README.md"],
        ),
        "reviewer": make_grant(
            "rev-1", "reviewer", task,
            ["read", "review", "handoff"], ["src/", "tests/"],
        ),
        "integrator": make_grant(
            "int-1", "integrator", task,
            ["read", "review", "integrate", "handoff"], ["src/", "tests/", "docs/"],
        ),
    }


def plan_handoff(g, *, handoff_id="h-1", sequence=1, previous_digest=None):
    return make_handoff(
        g["planner"], g["implementer"],
        handoff_id=handoff_id, sequence=sequence,
        base_commit=BASE, head_commit=BASE,
        changed_paths=[], artifacts=[],
        summary="plan ready for implementation",
        previous_digest=previous_digest,
    )


def build_chain(g=None):
    g = g or grants()
    h1 = plan_handoff(g)
    h2 = make_handoff(
        g["implementer"], g["reviewer"],
        handoff_id="h-2", sequence=2,
        base_commit=BASE, head_commit=HEAD2,
        changed_paths=["src/nova/governance.py"],
        artifacts=[{"kind": "patch", "digest": DIGEST_A}],
        summary="implementation ready for review",
        previous_digest=h1["digest"],
    )
    h3 = make_handoff(
        g["reviewer"], g["integrator"],
        handoff_id="h-3", sequence=3,
        base_commit=HEAD2, head_commit=HEAD3,
        changed_paths=["tests/test_agent_governance.py"],
        artifacts=[{"kind": "tests", "digest": DIGEST_B}],
        summary="review passed with no blocking findings",
        previous_digest=h2["digest"],
    )
    h4 = make_handoff(
        g["integrator"], g["planner"],
        handoff_id="h-4", sequence=4,
        base_commit=HEAD3, head_commit=HEAD4,
        changed_paths=[], artifacts=[{"kind": "receipt", "digest": DIGEST_A}],
        summary="integrated; planning next item",
        previous_digest=h3["digest"],
    )
    return [h1, h2, h3, h4]


def resign(handoff, **changes):
    updated = copy.deepcopy(handoff)
    for key, value in changes.items():
        updated[key] = value
    body = {key: value for key, value in updated.items() if key != "digest"}
    updated["digest"] = hashlib.sha256(canonical_json_bytes(body, "test handoff")).hexdigest()
    return validate_handoff(updated)


class RoleAndBranchTests(unittest.TestCase):
    def test_roles_actions_and_transitions(self):
        self.assertEqual(list_roles(), ["implementer", "integrator", "observer", "planner", "reviewer"])
        self.assertEqual(role_actions("observer"), frozenset({"read"}))
        self.assertEqual(
            role_actions("implementer"),
            frozenset({"read", "propose", "write", "test", "handoff"}),
        )
        self.assertEqual(role_actions("integrator"), frozenset({"read", "review", "integrate", "handoff"}))
        self.assertNotIn("write", role_actions("reviewer"))
        self.assertEqual(handoff_transitions("planner"), frozenset({"implementer"}))
        self.assertEqual(handoff_transitions("implementer"), frozenset({"reviewer", "planner"}))
        self.assertEqual(handoff_transitions("observer"), frozenset())
        with self.assertRaises(NovaError):
            role_actions("admin")
        with self.assertRaises(NovaError):
            handoff_transitions("root")

    def test_task_branch_and_branch_validation(self):
        self.assertEqual(task_branch("planner-1", "U14-4"), "agent/planner-1/U14-4")
        self.assertEqual(task_branch("a", "X-3"), "agent/a/X-3")
        self.assertEqual(validate_branch("agent/impl-1/U14-4", agent="impl-1", task_id="U14-4"), "agent/impl-1/U14-4")
        for bad_agent in ("Planner", "a b", "", "-a", "a" * 33, "../x"):
            with self.assertRaises(NovaError):
                task_branch(bad_agent, TASK)
        for bad_task in ("u14-4", "U14", "U14-4-1", "U/14", "", "S14-4x"):
            with self.assertRaises(NovaError):
                task_branch("impl-1", bad_task)
        self.assertTrue(is_protected_branch("main"))
        self.assertTrue(is_protected_branch("master"))
        self.assertTrue(is_protected_branch("release/1.0"))
        self.assertFalse(is_protected_branch("agent/impl-1/U14-4"))
        for bad in ("main", "release/1.0", "feature/x", "agent/impl-1", "agent/Impl/U14-4", "refs/heads/agent/a/U14-4", 7):
            with self.assertRaises(NovaError):
                validate_branch(bad)
        with self.assertRaises(NovaError) as ctx:
            validate_branch("agent/other/U14-4", agent="impl-1")
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        with self.assertRaises(NovaError) as ctx:
            validate_branch("agent/impl-1/U14-5", task_id="U14-4")
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)


class GrantTests(unittest.TestCase):
    def test_make_and_validate_grant_defaults_and_shape(self):
        observer = make_grant("obs-1", "observer", TASK, allowed_paths=["src/"])
        self.assertEqual(observer["format"], GRANT_FORMAT)
        self.assertEqual(observer["branch"], "agent/obs-1/U14-4")
        self.assertEqual(observer["actions"], ["read"])
        self.assertEqual(observer["allowed_paths"], ["src/"])
        implementer = make_grant(
            "impl-1", "implementer", TASK,
            ["write", "read", "write"], ["src/nova/", "tests/test_x.py"],
        )
        self.assertEqual(implementer["actions"], ["read", "write"])
        self.assertEqual(validate_grant(implementer), implementer)
        self.assertNotEqual(validate_grant(implementer), observer)
        copy_of = validate_grant(implementer)
        copy_of["actions"].append("test")
        self.assertEqual(implementer["actions"], ["read", "write"])

    def test_grant_rejects_unknown_fields_formats_and_role_violations(self):
        base = make_grant("impl-1", "implementer", TASK, ["read", "write"], ["src/"])
        with self.assertRaises(NovaError):
            validate_grant([])
        for mutate in (
            lambda g: g.update(format="nova.agent-grant/9.9"),
            lambda g: g.update(extra=1),
            lambda g: g.pop("branch"),
            lambda g: g.update(role="admin"),
            lambda g: g.update(agent="Bad Agent"),
            lambda g: g.update(task_id="u14-4"),
            lambda g: g.update(branch="agent/other/U14-4"),
            lambda g: g.update(branch="main"),
            lambda g: g.update(actions=[]),
            lambda g: g.update(actions=["write", "read"]),
            lambda g: g.update(actions=["read", "read"]),
            lambda g: g.update(actions=["read", "integrate"]),
            lambda g: g.update(actions=["read", True]),
            lambda g: g.update(allowed_paths=[]),
            lambda g: g.update(allowed_paths=["src/", "src/"]),
            lambda g: g.update(allowed_paths=["../src/"]),
            lambda g: g.update(allowed_paths=["/src/"]),
            lambda g: g.update(allowed_paths=["src//nova/"]),
            lambda g: g.update(allowed_paths=["src/", "src/nova/"], actions=["read", "write", "write"]),
        ):
            candidate = copy.deepcopy(base)
            mutate(candidate)
            with self.assertRaises(NovaError):
                validate_grant(candidate)
        with self.assertRaises(NovaError):
            make_grant("impl-1", "implementer", TASK, ["integrate"], ["src/"])
        with self.assertRaises(NovaError):
            make_grant("impl-1", "implementer", TASK, ["write"], ["spec/"])
        with self.assertRaises(NovaError):
            make_grant("impl-1", "implementer", TASK, ["write"], ["docs/spec/"])
        with self.assertRaises(NovaError):
            make_grant("impl-1", "implementer", TASK, ["write"], [".github/workflows/"])
        self.assertEqual(make_grant("impl-1", "implementer", TASK, ["write"], ["src/"])["actions"], ["write"])


class AuthorizeTests(unittest.TestCase):
    def setUp(self):
        self.g = grants()

    def test_allowed_actions_and_paths(self):
        impl = self.g["implementer"]
        branch = impl["branch"]
        self.assertTrue(authorize(impl, "read", "src/nova/governance.py", branch=branch))
        self.assertTrue(authorize(impl, "write", "src/nova/governance.py", branch=branch))
        self.assertTrue(authorize(impl, "test", "tests/test_agent_governance.py"))
        self.assertTrue(authorize(impl, "propose"))
        self.assertTrue(authorize(impl, "propose", "src/nova/governance.py"))
        self.assertTrue(authorize(impl, "handoff"))
        self.assertTrue(authorize(impl, "read", "README.md"))
        self.assertTrue(authorize(self.g["reviewer"], "review", "src/nova/governance.py"))
        self.assertTrue(authorize(self.g["reviewer"], "review"))
        self.assertTrue(authorize(self.g["integrator"], "integrate"))
        self.assertTrue(authorize(self.g["planner"], "read", "docs/design/x.md"))

    def test_role_and_grant_missing_actions_fail_with_capability_missing(self):
        cases = [
            (make_grant("obs-1", "observer", TASK, allowed_paths=["src/"]), "write", "src/x.py"),
            (self.g["planner"], "write", "src/x.py"),
            (self.g["reviewer"], "write", "src/x.py"),
            (self.g["reviewer"], "integrate"),
            (self.g["implementer"], "integrate"),
            (self.g["implementer"], "review", "src/x.py"),
        ]
        for grant, action, *path in cases:
            with self.assertRaises(NovaError) as ctx:
                authorize(grant, action, *path)
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING, (grant["role"], action))
            self.assertEqual(ctx.exception.category, ErrorCategory.CAPABILITY)
        narrow = make_grant("impl-2", "implementer", TASK, ["read", "write"], ["src/"])
        with self.assertRaises(NovaError) as ctx:
            authorize(narrow, "test", "src/x.py")
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)

    def test_branch_isolation_and_protected_branches(self):
        impl = self.g["implementer"]
        with self.assertRaises(NovaError) as ctx:
            authorize(impl, "read", "src/x.py", branch="agent/impl-1/U14-5")
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        for protected in ("main", "master", "release/1.0"):
            with self.assertRaises(NovaError) as ctx:
                authorize(impl, "write", "src/x.py", branch=protected)
            self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        with self.assertRaises(NovaError):
            authorize(impl, "read", "src/x.py", branch=3)

    def test_scope_protected_paths_and_malformed_paths(self):
        impl = self.g["implementer"]
        for action, path in (
            ("read", "docs/other.md"),
            ("write", "docs/other.md"),
            ("write", "src/other/x.py"),
            ("read", "../secret"),
            ("write", "spec/NOVA-IR-v0.1.md"),
            ("write", "docs/spec/agent-protocol-0.1.md"),
            ("write", ".github/workflows/ci.yml"),
            ("read", "/etc/passwd"),
            ("read", "src\\nova\\x.py"),
            ("read", "src/nova/"),
        ):
            with self.assertRaises(NovaError, msg=(action, path)):
                authorize(impl, action, path)
        read_spec = make_grant("obs-2", "observer", TASK, ["read"], ["spec/", "docs/spec/"])
        self.assertTrue(authorize(read_spec, "read", "spec/NOVA-IR-v0.1.md"))
        self.assertTrue(authorize(read_spec, "read", "docs/spec/c-abi-0.1.md"))
        with self.assertRaises(NovaError):
            authorize(read_spec, "read", "spec")
        reviewer = self.g["reviewer"]
        with self.assertRaises(NovaError):
            authorize(reviewer, "review", "docs/design/x.md")

    def test_path_requirements_and_unknown_actions(self):
        impl = self.g["implementer"]
        for action in ("read", "write", "test"):
            with self.assertRaises(NovaError):
                authorize(impl, action)
        with self.assertRaises(NovaError) as ctx:
            authorize(impl, "delete", "src/x.py")
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        with self.assertRaises(NovaError):
            authorize(impl, 3)
        with self.assertRaises(NovaError):
            authorize({"format": GRANT_FORMAT}, "read", "src/x.py")


class HandoffValidationTests(unittest.TestCase):
    def setUp(self):
        self.g = grants()

    def test_build_validate_and_digest(self):
        h1 = plan_handoff(self.g)
        self.assertEqual(h1["format"], HANDOFF_FORMAT)
        self.assertEqual(h1["from"], {"agent": "planner-1", "role": "planner"})
        self.assertEqual(h1["to"], {"agent": "impl-1", "role": "implementer"})
        self.assertEqual(h1["from_branch"], "agent/planner-1/U14-4")
        self.assertEqual(h1["to_branch"], "agent/impl-1/U14-4")
        self.assertIsNone(h1["previous_digest"])
        body = {key: value for key, value in h1.items() if key != "digest"}
        self.assertEqual(h1["digest"], hashlib.sha256(canonical_json_bytes(body)).hexdigest())
        self.assertEqual(validate_handoff(h1), h1)
        h2 = make_handoff(
            self.g["implementer"], self.g["reviewer"],
            handoff_id="h-2", sequence=2,
            base_commit=BASE, head_commit=HEAD2,
            changed_paths=["tests/b.py", "src/nova/a.py"],
            artifacts=[{"kind": "tests", "digest": DIGEST_B}, {"kind": "patch", "digest": DIGEST_A}],
            summary="ready",
            previous_digest=h1["digest"],
        )
        self.assertEqual(h2["changed_paths"], ["src/nova/a.py", "tests/b.py"])
        self.assertEqual(h2["artifacts"], [{"kind": "patch", "digest": DIGEST_A}, {"kind": "tests", "digest": DIGEST_B}])
        self.assertEqual(h2["previous_digest"], h1["digest"])
        # Defensive copies: mutating the validated copy cannot alter grants or inputs.
        copy_of = validate_handoff(h2)
        copy_of["changed_paths"].append("src/nova/z.py")
        self.assertEqual(h2["changed_paths"], ["src/nova/a.py", "tests/b.py"])

    def test_changed_paths_are_scoped_to_sender_write_and_receiver_read(self):
        impl, rev = self.g["implementer"], self.g["reviewer"]
        with self.assertRaises(NovaError):
            make_handoff(
                impl, rev, handoff_id="h-2", sequence=2,
                base_commit=BASE, head_commit=HEAD2,
                changed_paths=["docs/design/x.md"], summary="out of sender scope",
                previous_digest=DIGEST_A,
            )
        narrow_rev = make_grant("rev-1", "reviewer", TASK, ["read", "review", "handoff"], ["tests/"])
        with self.assertRaises(NovaError):
            make_handoff(
                impl, narrow_rev, handoff_id="h-2", sequence=2,
                base_commit=BASE, head_commit=HEAD2,
                changed_paths=["src/nova/a.py"], summary="out of receiver scope",
                previous_digest=DIGEST_A,
            )
        with self.assertRaises(NovaError) as ctx:
            make_handoff(
                impl, rev, handoff_id="h-2", sequence=2,
                base_commit=BASE, head_commit=HEAD2,
                changed_paths=["spec/NOVA-IR-v0.1.md"], summary="protected",
                previous_digest=DIGEST_A,
            )
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        with self.assertRaises(NovaError):
            make_handoff(
                impl, rev, handoff_id="h-2", sequence=2,
                base_commit=BASE, head_commit=HEAD2,
                changed_paths=["src/nova/a.py", "src/nova/a.py"], summary="dup",
                previous_digest=DIGEST_A,
            )
        with self.assertRaises(NovaError):
            make_handoff(
                self.g["planner"], impl, handoff_id="h-1", sequence=1,
                base_commit=BASE, head_commit=BASE,
                changed_paths=["src/nova/a.py"], summary="planner lacks write",
            )

    def test_party_transition_and_grant_checks(self):
        p, i, r = self.g["planner"], self.g["implementer"], self.g["reviewer"]
        with self.assertRaises(NovaError) as ctx:
            make_handoff(
                p, r, handoff_id="h-1", sequence=1,
                base_commit=BASE, head_commit=BASE,
                summary="invalid transition",
            )
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        same_agent = make_grant("planner-1", "reviewer", TASK, ["read", "review", "handoff"], ["src/"])
        with self.assertRaises(NovaError):
            make_handoff(
                p, same_agent, handoff_id="h-1", sequence=1,
                base_commit=BASE, head_commit=BASE, summary="self handoff",
            )
        no_handoff = make_grant("impl-1", "implementer", TASK, ["read", "write"], ["src/"])
        with self.assertRaises(NovaError) as ctx:
            make_handoff(
                no_handoff, r, handoff_id="h-1", sequence=1,
                base_commit=BASE, head_commit=BASE, summary="missing action",
            )
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_MISSING)
        no_handoff_receiver = make_grant("planner-1", "planner", TASK, ["read", "propose"], ["src/"])
        with self.assertRaises(NovaError):
            make_handoff(
                i, no_handoff_receiver, handoff_id="h-1", sequence=1,
                base_commit=BASE, head_commit=BASE, summary="receiver cannot hand off",
            )
        other = grants(OTHER_TASK)
        with self.assertRaises(NovaError):
            make_handoff(
                p, other["implementer"], handoff_id="h-1", sequence=1,
                base_commit=BASE, head_commit=BASE, summary="task mismatch",
            )
        observer = make_grant("obs-1", "observer", TASK, ["read"], ["src/"])
        with self.assertRaises(NovaError):
            make_handoff(
                observer, i, handoff_id="h-1", sequence=1,
                base_commit=BASE, head_commit=BASE, summary="observer cannot send",
            )

    def test_field_and_digest_tamper_rejection(self):
        h1 = plan_handoff(self.g)
        tampered = copy.deepcopy(h1)
        tampered["summary"] = "changed"
        with self.assertRaises(NovaError) as ctx:
            validate_handoff(tampered)
        self.assertIn("digest", str(ctx.exception))
        for mutate in (
            lambda h: h.update(extra=1),
            lambda h: h.pop("summary"),
            lambda h: h.update(format="nova.agent-handoff/9.9"),
            lambda h: h.update(handoff_id="../bad"),
            lambda h: h.update(sequence=0),
            lambda h: h.update(sequence=True),
            lambda h: h.update(task_id="u14-4"),
            lambda h: h.update(from_branch="main"),
            lambda h: h.update(to_branch="agent/impl-1/U14-5"),
            lambda h: h.update(to_branch=h["from_branch"]),
            lambda h: h.update(base_commit="abc"),
            lambda h: h.update(changed_paths=["../x"]),
            lambda h: h.update(changed_paths=["src/b.py", "src/a.py"]),
            lambda h: h.update(changed_paths=["src/a.py", "src/a.py"]),
            lambda h: h.update(artifacts=[{"kind": "unknown", "digest": DIGEST_A}]),
            lambda h: h.update(artifacts=[{"kind": "patch", "digest": "ABC"}]),
            lambda h: h.update(artifacts=[{"kind": "patch", "digest": DIGEST_A, "extra": 1}]),
            lambda h: h.update(artifacts=[{"kind": "tests", "digest": DIGEST_B}, {"kind": "patch", "digest": DIGEST_A}]),
            lambda h: h.update(summary=""),
            lambda h: h.update(summary="x" * 4097),
            lambda h: h.update(summary=3),
            lambda h: h.update(sequence=2, previous_digest=None),
            lambda h: h.update(sequence=1, previous_digest=DIGEST_A),
            lambda h: h.update(digest="0" * 64),
            lambda h: h.update({"from": {"agent": "planner-1"}}),
            lambda h: h.update(to={"agent": "impl-1", "role": "observer"}),
        ):
            candidate = copy.deepcopy(h1)
            mutate(candidate)
            with self.assertRaises(NovaError, msg=str(candidate)[:200]):
                validate_handoff(candidate)
        self.assertEqual(validate_handoff(h1), h1)

    def test_changed_paths_require_distinct_commits(self):
        with self.assertRaises(NovaError):
            make_handoff(
                self.g["implementer"], self.g["reviewer"],
                handoff_id="h-2", sequence=2,
                base_commit=BASE, head_commit=BASE,
                changed_paths=["src/nova/a.py"], summary="same commit",
                previous_digest=DIGEST_A,
            )
        # Re-signing does not bypass field validation.
        with self.assertRaises(NovaError):
            resign(build_chain(self.g)[1], base_commit=BASE, head_commit=BASE)
        no_changes = make_handoff(
            self.g["planner"], self.g["implementer"],
            handoff_id="h-1", sequence=1,
            base_commit=BASE, head_commit=BASE,
            changed_paths=[], summary="same commit without changes",
        )
        self.assertEqual(no_changes["base_commit"], no_changes["head_commit"])


class HandoffChainTests(unittest.TestCase):
    def setUp(self):
        self.g = grants()
        self.chain = build_chain(self.g)

    def test_verify_full_chain_and_report(self):
        report = verify_handoff_chain(self.chain)
        self.assertEqual(report["format"], HANDOFF_REPORT_FORMAT)
        self.assertEqual(report["count"], 4)
        self.assertEqual(report["task_id"], TASK)
        self.assertEqual(report["first_digest"], self.chain[0]["digest"])
        self.assertEqual(report["root_digest"], self.chain[-1]["digest"])
        self.assertEqual(report["agents"], ["impl-1", "int-1", "planner-1", "rev-1"])
        self.assertTrue(report["chain_valid"])
        self.assertFalse(report["authenticated"])
        self.assertFalse(report["formal_proof"])
        self.assertEqual(verify_handoff_chain([])["count"], 0)
        self.assertIsNone(verify_handoff_chain([])["root_digest"])
        with self.assertRaises(NovaError):
            verify_handoff_chain("not a list")

    def test_log_append_verify_and_isolation(self):
        log = HandoffLog()
        self.assertEqual(len(log), 0)
        self.assertIsNone(log.root_digest)
        for handoff in self.chain:
            digest = log.append(handoff)
            self.assertEqual(digest, handoff["digest"])
        self.assertEqual(len(log), 4)
        self.assertEqual(log.root_digest, self.chain[-1]["digest"])
        report = log.verify()
        self.assertEqual(report["root_digest"], log.root_digest)
        exported = log.handoffs
        exported[0]["summary"] = "mutated"
        exported.clear()
        self.assertEqual(len(log), 4)
        self.assertEqual(log.handoffs[0]["summary"], "plan ready for implementation")
        rebuilt = HandoffLog.from_handoffs(self.chain)
        self.assertEqual(rebuilt.verify(), report)
        with self.assertRaises(NovaError):
            HandoffLog.from_handoffs("bad")

    def test_log_rejects_broken_chain_links(self):
        log = HandoffLog()
        log.append(self.chain[0])
        with self.assertRaises(NovaError) as ctx:
            log.append(self.chain[0])
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)
        with self.assertRaises(NovaError):
            log.append(self.chain[2])
        with self.assertRaises(NovaError):
            HandoffLog().append(self.chain[1])
        self.assertEqual(len(log), 1)

    def test_link_checks_reject_mismatched_previous_task_agent_and_branch(self):
        h1, h2 = self.chain[0], self.chain[1]
        log = HandoffLog()
        log.append(h1)
        wrong_prev = resign(h2, previous_digest=DIGEST_A)
        with self.assertRaises(NovaError):
            log.append(wrong_prev)
        other = grants(OTHER_TASK)
        other_h2 = make_handoff(
            other["implementer"], other["reviewer"],
            handoff_id="oh-2", sequence=2,
            base_commit=BASE, head_commit=HEAD2,
            changed_paths=["src/nova/a.py"], summary="other task",
            previous_digest=h1["digest"],
        )
        with self.assertRaises(NovaError):
            log.append(other_h2)
        other_agent_sender = make_grant("impl-2", "implementer", TASK, ["read", "write", "test", "handoff"], ["src/nova/"])
        wrong_sender = make_handoff(
            other_agent_sender, self.g["reviewer"],
            handoff_id="h-2", sequence=2,
            base_commit=BASE, head_commit=HEAD2,
            changed_paths=["src/nova/a.py"], summary="wrong sender",
            previous_digest=h1["digest"],
        )
        with self.assertRaises(NovaError):
            log.append(wrong_sender)
        # Same agent and branch but the wrong role cannot resume the chain.
        same_agent_reviewer = make_grant("impl-1", "reviewer", TASK, ["read", "review", "handoff"], ["src/"])
        wrong_role_sender = make_handoff(
            same_agent_reviewer, self.g["integrator"],
            handoff_id="h-2", sequence=2,
            base_commit=BASE, head_commit=BASE,
            changed_paths=[], summary="wrong role",
            previous_digest=h1["digest"],
        )
        with self.assertRaises(NovaError) as ctx:
            log.append(wrong_role_sender)
        self.assertEqual(ctx.exception.code, ErrorCode.CAPABILITY_AUTHORITY)

    def test_verify_rejects_sequence_gaps_duplicates_and_modified_history(self):
        with self.assertRaises(NovaError):
            verify_handoff_chain(self.chain[1:])
        duplicate = copy.deepcopy(self.chain[1])
        duplicate["handoff_id"] = self.chain[0]["handoff_id"]
        duplicate = resign(duplicate)
        with self.assertRaises(NovaError):
            verify_handoff_chain([self.chain[0], duplicate])
        modified_history = list(self.chain)
        modified_history[1] = resign(self.chain[1], summary="rewritten review note")
        with self.assertRaises(NovaError):
            verify_handoff_chain(modified_history)
        # Re-signing the last item in isolation is accepted: the chain is only
        # tamper-evident relative to an externally anchored root digest.
        resigned_tail = list(self.chain)
        resigned_tail[-1] = resign(self.chain[-1], summary="rewritten tail")
        report = verify_handoff_chain(resigned_tail)
        self.assertNotEqual(report["root_digest"], self.chain[-1]["digest"])
        self.assertTrue(report["chain_valid"])

    def test_summary_and_non_claims(self):
        summary = governance_summary()
        self.assertEqual(summary["grant_format"], GRANT_FORMAT)
        self.assertEqual(summary["handoff_format"], HANDOFF_FORMAT)
        self.assertEqual(summary["report_format"], HANDOFF_REPORT_FORMAT)
        self.assertEqual(summary["roles"]["observer"]["actions"], ["read"])
        self.assertEqual(summary["roles"]["planner"]["handoff_targets"], ["implementer"])
        self.assertEqual(summary["protected_write_prefixes"], ["spec/", "docs/spec/", ".github/"])
        self.assertIn("main", summary["protected_branches"])
        joined = " ".join(summary["non_claims"])
        self.assertIn("not signatures", joined)
        self.assertIn("not proof", joined)
        self.assertEqual(json.loads(json.dumps(summary)), summary)


if __name__ == "__main__":
    unittest.main()
