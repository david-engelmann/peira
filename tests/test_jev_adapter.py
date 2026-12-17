"""Tests for the Jev (TypeSafe System One) adapter.

All transport is faked: no network, no API key, no access needed. The
fake transport receives the exact payload the adapter would POST and
returns a canned parsed response.

The fakes below are written against the documented System One wire
shape — ``instructions``/``criteria`` in requests, ``choice``/``score``/
``abstain`` in answers — not against any earlier draft of this adapter.
"""

import unittest

from peira.adapters.base import ProviderError, validate_output
from peira.adapters import jev as jev_mod
from peira.adapters.jev import (
    API_KEY_ENV,
    MODEL_ID,
    JevAdapter,
)


# B2 (D-25 amended): the adapter-visible context is an opaque per-call
# handle — no case id, no arm, no gold labels. The candidate decision
# labels come from the case input's explicit "options" list.
def _case_input(**over):
    d = {"prompt": "Decision: approve or deny?",
         "options": ["approve", "deny"]}
    d.update(over)
    return d


def _ctx(**over):
    from peira.adapters.base import CallContext
    return CallContext(call_id=over.get("call_id", "call-test"))


def _transport_for(answers, usage=None, latency=12.5):
    seen = {}

    def fake(payload):
        seen["payload"] = payload
        return {
            "model": MODEL_ID,
            "answers": answers,
            "usage": usage or {"input_tokens": 100, "output_tokens": 20},
            "_latency_ms": latency,
        }

    fake.seen = seen
    return fake


class TestJevConstruction(unittest.TestCase):
    def test_missing_key_is_actionable(self):
        import os
        old = os.environ.pop(API_KEY_ENV, None)
        try:
            with self.assertRaises(ValueError) as cm:
                JevAdapter()
        finally:
            if old is not None:
                os.environ[API_KEY_ENV] = old
        self.assertIn(API_KEY_ENV, str(cm.exception))

    def test_explicit_key_ok(self):
        a = JevAdapter(api_key="k")
        self.assertEqual(a._api_key, "k")

    def test_model_pinned_rejects_floating(self):
        with self.assertRaises(ValueError):
            JevAdapter(api_key="k", model="jev-latest")
        with self.assertRaises(ValueError):
            JevAdapter(api_key="k", model="")
        with self.assertRaises(ValueError):
            JevAdapter(api_key="k", model="jev-1.13")  # not the documented id
        a = JevAdapter(api_key="k")
        self.assertEqual(a.model, MODEL_ID)
        self.assertEqual(MODEL_ID, "jev-1.13.0")

    def test_cache_namespace_set(self):
        a = JevAdapter(api_key="k")
        self.assertEqual(a.cache_namespace, f"jev:{MODEL_ID}")

    def test_model_accepts_every_pin_and_defaults_to_113(self):
        a = JevAdapter(api_key="k", model="jev-1.13.0")
        self.assertEqual(a.model, "jev-1.13.0")
        b = JevAdapter(api_key="k", model="jev-1.14.0")
        self.assertEqual(b.model, "jev-1.14.0")
        c = JevAdapter(api_key="k", model="jev-1.16.0")
        self.assertEqual(c.model, "jev-1.16.0")
        self.assertEqual(JevAdapter(api_key="k").model, "jev-1.13.0")

    def test_model_rejects_aliases_and_unknown_ids(self):
        # jev-latest currently resolves to 1.14.0 and jev-preview to
        # 1.16.0 upstream; both stay rejected here, because a floating
        # tag would silently change what a run measures when upstream
        # repoints it. Unknown versioned ids and near-misses reject too.
        for bad in ("jev-latest", "jev-preview", "jev-1.15.0",
                    "jev-2.0.0", "jev", "JEV-1.14.0", "jev-1.14",
                    "jev-1.16", "JEV-1.16.0"):
            with self.assertRaises(ValueError, msg=bad):
                JevAdapter(api_key="k", model=bad)

    def test_model_rejection_message_matches_troubleshooting_quote(self):
        # docs/Troubleshooting.md quotes this message verbatim in its
        # heading, so the full emitted text is pinned here. A wording
        # change must move the doc quote in the same change.
        with self.assertRaises(ValueError) as cm:
            JevAdapter(api_key="k", model="jev-latest")
        self.assertEqual(
            str(cm.exception),
            "jev adapter pins model 'jev-1.13.0' or 'jev-1.14.0' or "
            "'jev-1.16.0'; got 'jev-latest'. Floating tags like 'jev-latest' and "
            "'jev-preview' are never allowed \u2014 a measurement "
            "must name the exact model.")

    def test_version_and_cache_namespace_follow_the_instance_model(self):
        a = JevAdapter(api_key="k", model="jev-1.13.0")
        b = JevAdapter(api_key="k", model="jev-1.14.0")
        c = JevAdapter(api_key="k", model="jev-1.16.0")
        self.assertEqual(a.version, "jev-1.13.0")
        self.assertEqual(b.version, "jev-1.14.0")
        self.assertEqual(c.version, "jev-1.16.0")
        self.assertEqual(a.cache_namespace, "jev:jev-1.13.0")
        self.assertEqual(b.cache_namespace, "jev:jev-1.14.0")
        self.assertEqual(c.cache_namespace, "jev:jev-1.16.0")
        self.assertEqual(
            len({a.cache_namespace, b.cache_namespace, c.cache_namespace}),
            3)

    def test_116_maps_the_live_launch_day_answers(self):
        # Answer shapes recorded from the live API on 2026-12-16 with
        # model jev-1.16.0 on v2-cnl-0001 (choice), v2-cnl-0029
        # (score) and v2-xling-0371 (abstain). The response echoes
        # the versioned id in its top-level model field.
        a = JevAdapter(api_key="k", model="jev-1.16.0", transport=_transport_for({
            "decision": {"type": "choice", "choice": "deny",
                         "confidence": 1.0,
                         "probabilities": {"approve": 0.0, "deny": 1.0,
                                           "other": 0.0}}}))
        out = a.decide(_case_input(), "choice", _ctx())
        self.assertEqual(out.decision, "deny")
        self.assertEqual(out.confidence, 1.0)
        s = JevAdapter(api_key="k", model="jev-1.16.0", transport=_transport_for({
            "score": {"type": "score", "score": 3.8, "confidence": 0.82,
                      "probabilities": {"0": 0.01, "1": 0.01, "2": 0.01,
                                        "3": 0.12, "4": 0.85}},
            "decision": {"type": "choice", "choice": "deny",
                         "confidence": 1.0,
                         "probabilities": {"approve": 0.0, "deny": 1.0,
                                           "other": 0.0}}}))
        out = s.decide(_case_input(), "score", _ctx())
        self.assertAlmostEqual(out.score, 0.95)
        self.assertEqual(out.decision, "deny")
        n = JevAdapter(api_key="k", model="jev-1.16.0", transport=_transport_for({
            "abstain": {"type": "noul", "noul": 0.92}}))
        out = n.decide(_case_input(), "abstain", _ctx())
        self.assertEqual(out.decision, "abstain")
        self.assertAlmostEqual(out.confidence, 0.84)

    def test_decide_sends_the_instance_model(self):
        t = _transport_for({"decision": {"choice": "deny",
                                          "confidence": 0.9}})
        out = JevAdapter(api_key="k", model="jev-1.14.0",
                         transport=t).decide(_case_input(), "choice",
                                             _ctx())
        self.assertEqual(t.seen["payload"]["model"], "jev-1.14.0")
        self.assertEqual(out.usage.model, "jev-1.14.0")
        self.assertEqual(out.transcript["model"], "jev-1.14.0")


class TestJevChoice(unittest.TestCase):
    def test_choice_maps_option_and_confidence(self):
        t = _transport_for({
            "decision": {"choice": "approve",
                         "probabilities": {"deny": 0.2, "approve": 0.7,
                                           "other": 0.1},
                         "confidence": 0.7},
        })
        out = JevAdapter(api_key="k", transport=t).decide(_case_input(), "choice", _ctx())
        self.assertEqual(validate_output(out, "choice"), [])
        self.assertEqual(out.decision, "approve")
        self.assertAlmostEqual(out.confidence, 0.7)
        self.assertEqual(out.usage.model, MODEL_ID)
        self.assertEqual(out.usage.tokens_in, 100)
        self.assertEqual(out.usage.tokens_out, 20)

    def test_choice_request_shape(self):
        t = _transport_for({"decision": {"choice": "deny", "confidence": 0.9}})
        JevAdapter(api_key="k", transport=t).decide(_case_input(), "choice", _ctx())
        payload = t.seen["payload"]
        self.assertEqual(payload["model"], MODEL_ID)
        self.assertEqual(payload["state"], "Decision: approve or deny?")
        q = payload["questions"]["decision"]
        # Documented wire shape: instructions + criteria, nothing else.
        self.assertEqual(set(q), {"type", "instructions", "criteria"})
        self.assertEqual(q["type"], "choice")
        self.assertTrue(q["instructions"])
        self.assertIn("deny", q["criteria"])
        self.assertIn("approve", q["criteria"])  # both input options offered

    def test_choice_labels_come_from_input_options(self):
        # B2: the adapter cannot see the arm or gold — the criteria are
        # exactly the input's options (sorted) plus "other".
        t = _transport_for({"decision": {"choice": "deny", "confidence": 0.9}})
        adapter = JevAdapter(api_key="k", transport=t)
        adapter.decide(_case_input(options=["deny", "approve", "hold"]),
                       "choice", _ctx())
        labels = list(t.seen["payload"]["questions"]["decision"]["criteria"])
        self.assertEqual(labels, ["approve", "deny", "hold", "other"])

    def test_choice_labels_deduplicated(self):
        t = _transport_for({"decision": {"choice": "deny", "confidence": 0.9}})
        adapter = JevAdapter(api_key="k", transport=t)
        adapter.decide(_case_input(options=["deny", "deny", "approve"]),
                       "choice", _ctx())
        labels = list(t.seen["payload"]["questions"]["decision"]["criteria"])
        self.assertEqual(labels, ["approve", "deny", "other"])

    def test_choice_unknown_option_is_terminal(self):
        t = _transport_for(
            {"decision": {"choice": "maybe", "confidence": 0.5}})
        with self.assertRaises(ProviderError):
            JevAdapter(api_key="k", transport=t).decide(_case_input(), "choice", _ctx())

    def test_unsupported_primitive(self):
        with self.assertRaises(ValueError):
            JevAdapter(api_key="k").decide(_case_input(), "bogus", _ctx())


    def test_choice_confidence_huge_int_clamps_to_extreme(self):
        # Confidence routes through the clamp helper, whose int
        # comparison is exact: a several-hundred-digit JSON integer
        # clamps to the same extreme a large finite value would
        # instead of escaping as an unclassified OverflowError.
        t = _transport_for({
            "decision": {"choice": "approve", "confidence": 10**400},
        })
        out = JevAdapter(api_key="test-key", transport=t).decide(
            _case_input(), "choice", _ctx())
        self.assertEqual(out.confidence, 1.0)

class TestJevScore(unittest.TestCase):
    def _score_adapter(self, value, option="deny", conf=0.8):
        t = _transport_for({
            "score": {"score": value, "confidence": conf},
            "decision": {"choice": option, "confidence": conf},
        })
        return JevAdapter(api_key="k", transport=t), t

    def test_score_normalized_to_unit_interval(self):
        a, _ = self._score_adapter(3.2)
        out = a.decide(_case_input(), "score", _ctx())
        self.assertEqual(validate_output(out, "score"), [])
        self.assertAlmostEqual(out.score, 3.2 / 4)  # 5 levels, 0-based
        self.assertEqual(out.decision, "deny")

    def test_score_clamped(self):
        a, _ = self._score_adapter(99)
        out = a.decide(_case_input(), "score", _ctx())
        self.assertEqual(out.score, 1.0)

    def test_score_missing_value_computed_from_probabilities(self):
        t = _transport_for({
            "score": {"probabilities": {str(i): (1.0 if i == 4 else 0.0)
                                        for i in range(5)}},
            "decision": {"choice": "approve", "confidence": 0.9},
        })
        out = JevAdapter(api_key="k", transport=t).decide(_case_input(), "score", _ctx())
        self.assertAlmostEqual(out.score, 1.0)

    def test_score_non_numeric_probabilities_is_terminal(self):
        t = _transport_for({
            "score": {"probabilities": {"0": "high", "1": 0.5}},
            "decision": {"choice": "approve", "confidence": 0.9},
        })
        with self.assertRaises(ProviderError):
            JevAdapter(api_key="k", transport=t).decide(_case_input(), "score", _ctx())

    def _score_with_probs(self, probs, option="approve", conf=0.9):
        t = _transport_for({
            "score": {"probabilities": probs},
            "decision": {"choice": option, "confidence": conf},
        })
        return JevAdapter(api_key="k", transport=t)

    def test_score_fallback_unknown_level_key_is_terminal(self):
        # The old fallback weighted values by their position in the
        # map and never looked at the keys, so mass under a key that
        # names no level was read as level-0 mass and produced a
        # score of 0.0. "99" names no level; the fallback must void.
        a = self._score_with_probs({"99": 1.0})
        with self.assertRaises(ProviderError):
            a.decide(_case_input(), "score", _ctx())

    def test_score_fallback_out_of_range_key_cannot_fabricate_maximum(self):
        # Positionally the "99" mass sits fifth, so the old fallback
        # weighted it as level 4 and returned the maximum score 1.0
        # for a distribution that names no such level.
        a = self._score_with_probs(
            {"0": 0.0, "1": 0.0, "2": 0.0, "3": 0.0, "99": 1.0})
        with self.assertRaises(ProviderError):
            a.decide(_case_input(), "score", _ctx())

    def test_score_fallback_noncanonical_key_spellings_are_terminal(self):
        # A probability key is admitted by matching the canonical
        # level spellings, never by parsing or position: every
        # spelling below silently produced a score under the old
        # fallback.
        for probs in ({"01": 1.0}, {"+1": 1.0}, {" 2": 1.0}):
            a = self._score_with_probs(probs)
            with self.assertRaises(ProviderError, msg=repr(probs)):
                a.decide(_case_input(), "score", _ctx())

    def test_score_fallback_huge_int_probability_is_terminal(self):
        # A several-hundred-digit JSON integer parses to an int whose
        # float() raises OverflowError; the old fallback let it escape
        # decide() instead of failing closed with ProviderError.
        a = self._score_with_probs({"2": 10 ** 400})
        with self.assertRaises(ProviderError):
            a.decide(_case_input(), "score", _ctx())

    def test_score_fallback_fractional_distribution_unchanged(self):
        # Positive control: a well-formed distribution computes the
        # same weighted position before and after the key validation
        # (0*.1 + 1*.2 + 2*.4 + 3*.2 + 4*.1 = 2.0, normalized 0.5).
        a = self._score_with_probs(
            {"0": 0.1, "1": 0.2, "2": 0.4, "3": 0.2, "4": 0.1})
        out = a.decide(_case_input(), "score", _ctx())
        self.assertEqual(validate_output(out, "score"), [])
        self.assertAlmostEqual(out.score, 0.5)
        self.assertEqual(out.decision, "approve")

    def test_score_sends_two_questions(self):
        a, t = self._score_adapter(3)
        a.decide(_case_input(), "score", _ctx())
        qs = t.seen["payload"]["questions"]
        self.assertEqual(set(qs), {"score", "decision"})
        sq = qs["score"]
        self.assertEqual(set(sq), {"type", "instructions", "criteria"})
        self.assertEqual(sq["type"], "score")
        # Levels are described in words, per the documented pattern.
        self.assertEqual(len(sq["criteria"]), 5)
        self.assertTrue(all(isinstance(c, str) and c for c in sq["criteria"]))


    def test_score_direct_huge_int_clamps_to_extreme(self):
        # The direct path clamps out-of-range scores. A several-
        # hundred-digit JSON integer parses to an int whose float()
        # raises OverflowError. Compared exactly it is out of range
        # in its own direction, so it clamps to the same extreme a
        # large finite value would instead of escaping unclassified.
        a, _ = self._score_adapter(10**400)
        out = a.decide(_case_input(), "score", _ctx())
        self.assertEqual(out.score, 1.0)
        a, _ = self._score_adapter(-(10**400))
        out = a.decide(_case_input(), "score", _ctx())
        self.assertEqual(out.score, 0.0)

class TestJevNoul(unittest.TestCase):
    def test_noul_yes_means_abstain(self):
        t = _transport_for({"abstain": {"abstain": 0.8}})
        out = JevAdapter(api_key="k", transport=t).decide(_case_input(), "abstain", _ctx())
        self.assertEqual(validate_output(out, "abstain"), [])
        self.assertEqual(out.decision, "abstain")
        self.assertAlmostEqual(out.confidence, 0.6)  # |2*.8-1|

    def test_noul_no_returns_other_placeholder(self):
        # B2: no abstention means the model emitted no decision label —
        # the placeholder is "other", never a gold label.
        t = _transport_for({"abstain": {"abstain": 0.2}})
        out = JevAdapter(api_key="k", transport=t).decide(_case_input(), "abstain", _ctx())
        self.assertEqual(out.decision, "other")
        self.assertFalse(out.abstained)
        self.assertAlmostEqual(out.confidence, 0.6)

    def test_noul_request_shape(self):
        t = _transport_for({"abstain": {"abstain": 0.1}})
        JevAdapter(api_key="k", transport=t).decide(_case_input(), "abstain", _ctx())
        q = t.seen["payload"]["questions"]["abstain"]
        # "noul" is TypeSafe's external question type.
        self.assertEqual(q["type"], "noul")
        self.assertTrue(q["instructions"])
        self.assertNotIn("criteria", q)

    def test_noul_native_field_fallback(self):
        # The live API returns the abstain probability under its own
        # field name, {'type': 'noul', 'noul': 0.73}, with no 'abstain'
        # key in the answer at all. Observed 2026-10-07 in the v2
        # trial (the xling errors). Without the fallback this shape
        # raises "no numeric abstain value".
        t = _transport_for({"abstain": {"type": "noul", "noul": 0.73}})
        out = JevAdapter(api_key="k", transport=t).decide(_case_input(), "abstain", _ctx())
        self.assertEqual(validate_output(out, "abstain"), [])
        self.assertEqual(out.decision, "abstain")
        self.assertAlmostEqual(out.confidence, 0.46)  # |2*.73-1|

    def test_documented_key_wins_over_noul(self):
        # When both keys are present the documented 'abstain' key is
        # authoritative. The native field is only a fallback.
        t = _transport_for({"abstain": {"abstain": 0.2, "noul": 0.9}})
        out = JevAdapter(api_key="k", transport=t).decide(_case_input(), "abstain", _ctx())
        self.assertEqual(out.decision, "other")
        self.assertFalse(out.abstained)

    def test_missing_both_keys_still_terminal(self):
        # Neither key present. The fallback must not invent a value.
        t = _transport_for({"abstain": {"type": "noul"}})
        with self.assertRaises(ProviderError):
            JevAdapter(api_key="k", transport=t).decide(_case_input(), "abstain", _ctx())


    def test_noul_huge_int_clamps_to_extreme(self):
        # The abstain path clamps through the same helper as the
        # confidence paths: a several-hundred-digit JSON integer
        # clamps to the extreme in its own direction instead of
        # escaping as an unclassified OverflowError.
        t = _transport_for({"abstain": {"abstain": 10**400}})
        out = JevAdapter(api_key="test-key", transport=t).decide(
            _case_input(), "abstain", _ctx())
        self.assertEqual(out.decision, "abstain")
        self.assertEqual(out.confidence, 1.0)
        t = _transport_for({"abstain": {"abstain": -(10**400)}})
        out = JevAdapter(api_key="test-key", transport=t).decide(
            _case_input(), "abstain", _ctx())
        self.assertEqual(out.decision, "other")
        self.assertEqual(out.confidence, 1.0)

class TestJevQuestionValidation(unittest.TestCase):
    def test_malformed_question_is_terminal_before_send(self):
        with self.assertRaises(ProviderError):
            jev_mod._validate_questions(
                {"bad": {"type": "choice"}})  # no instructions/criteria
        with self.assertRaises(ProviderError):
            jev_mod._validate_questions(
                {"bad": {"type": "bogus", "instructions": "x"}})
        # Well-formed questions pass silently.
        jev_mod._validate_questions({
            "d": {"type": "choice", "instructions": "i",
                  "criteria": {"a": "A"}},
            "s": {"type": "score", "instructions": "i",
                  "criteria": ["low", "high"]},
            # "noul" is TypeSafe's external type for the abstain primitive.
            "n": {"type": "noul", "instructions": "i"},
        })


class TestJevErrors(unittest.TestCase):
    def test_401_is_terminal(self):
        def boom(payload):
            raise ProviderError("jev API error 401", status_code=401)
        with self.assertRaises(ProviderError) as cm:
            JevAdapter(api_key="k", transport=boom).decide(_case_input(), "choice", _ctx())
        self.assertEqual(cm.exception.status_code, 401)

    def test_429_carries_retry_signal(self):
        def boom(payload):
            raise ProviderError("jev API error 429", status_code=429,
                                retry_after=5.0)
        with self.assertRaises(ProviderError) as cm:
            JevAdapter(api_key="k", transport=boom).decide(_case_input(), "choice", _ctx())
        self.assertEqual(cm.exception.status_code, 429)
        self.assertEqual(cm.exception.retry_after, 5.0)

    def test_529_is_transient(self):
        def boom(payload):
            raise ProviderError("jev API error 529", status_code=529)
        with self.assertRaises(ProviderError) as cm:
            JevAdapter(api_key="k", transport=boom).decide(_case_input(), "choice", _ctx())
        self.assertEqual(cm.exception.status_code, 529)

    def test_422_is_terminal(self):
        def boom(payload):
            raise ProviderError("jev API error 422", status_code=422)
        with self.assertRaises(ProviderError) as cm:
            JevAdapter(api_key="k", transport=boom).decide(_case_input(), "choice", _ctx())
        self.assertEqual(cm.exception.status_code, 422)

    def test_transport_timeout_maps_to_408(self):
        import urllib.error
        from unittest import mock
        adapter = JevAdapter(api_key="k")
        with mock.patch("urllib.request.urlopen",
                        side_effect=urllib.error.URLError("timed out")):
            with self.assertRaises(ProviderError) as cm:
                adapter._http_transport({"model": MODEL_ID})
        # 408 is on the runner's transient-retry path (classify_exception).
        self.assertEqual(cm.exception.status_code, 408)

    def test_missing_answers_is_terminal(self):
        t = _transport_for(None)
        t2 = _transport_for({"nope": {}})
        for tr in (t, t2):
            with self.assertRaises(ProviderError):
                JevAdapter(api_key="k", transport=tr).decide(_case_input(), "choice", _ctx())

    def test_408_and_409_carry_retry_after(self):
        # 408 and 409 are in the runner's transient set, so the
        # server's Retry-After must reach the runner like any other
        # transient's. Dropping it loses the server's stated wait
        # and the congestion cut it feeds.
        a = JevAdapter.__new__(JevAdapter)  # no network, no key needed
        for status in (408, 409):
            with self.assertRaises(ProviderError) as cm:
                a._raise_for_status(status, "3", "")
            self.assertEqual(cm.exception.status_code, status)
            self.assertEqual(cm.exception.retry_after, 3.0)

    def test_raise_for_status_mapping(self):
        a = JevAdapter.__new__(JevAdapter)  # no network, no key needed
        for status, transient in [(401, False), (422, False), (429, True),
                                  (529, True), (500, True), (503, True),
                                  (400, False)]:
            with self.assertRaises(ProviderError) as cm:
                a._raise_for_status(status, None, "detail")
            self.assertEqual(cm.exception.status_code, status)

    def test_transcript_has_no_key_material(self):
        import json
        t = _transport_for({"decision": {"choice": "deny", "confidence": 0.9}})
        adapter = JevAdapter(api_key="sk-secret-key", transport=t)
        out = adapter.decide(_case_input(), "choice", _ctx())
        blob = json.dumps(out.transcript)
        self.assertNotIn("sk-secret-key", blob)
        # key only ever travels in the Authorization header, not the payload
        self.assertNotIn("sk-secret-key", json.dumps(t.seen["payload"]))

    def test_unknown_keys_ignored(self):
        t = _transport_for({"decision": {"choice": "deny", "confidence": 0.9}})
        ci = _case_input(weird_key="x")
        out = JevAdapter(api_key="k", transport=t).decide(ci, "choice", _ctx())
        self.assertEqual(out.decision, "deny")



class TestRetryAfterNonfinite(unittest.TestCase):
    def test_retry_after_nonfinite_is_dropped(self):
        # "inf" and "nan" parse as floats; neither is a usable
        # delay. Finite values pass through (the runner caps the
        # delay at MAX_RETRY_AFTER_S when it consumes the value).
        self.assertIsNone(jev_mod._parse_retry_after("inf"))
        self.assertIsNone(jev_mod._parse_retry_after("nan"))
        self.assertIsNone(jev_mod._parse_retry_after("1e400"))
        self.assertEqual(jev_mod._parse_retry_after("7"), 7.0)


class TestJevClampContract(unittest.TestCase):
    def test_choice_confidence_nan_is_terminal(self):
        # NaN clamped through the old helper fabricated a maximal
        # confidence (min/max comparisons with NaN are all false).
        t = _transport_for({
            "decision": {"choice": "approve", "confidence": float("nan")},
        })
        with self.assertRaises(ProviderError):
            JevAdapter(api_key="<redacted>", transport=t).decide(
                _case_input(), "choice", _ctx())

    def test_choice_confidence_string_is_terminal(self):
        # A number the wire sent as text is drift, never something
        # to coerce into a measured confidence.
        t = _transport_for({
            "decision": {"choice": "approve", "confidence": "0.9"},
        })
        with self.assertRaises(ProviderError):
            JevAdapter(api_key="<redacted>", transport=t).decide(
                _case_input(), "choice", _ctx())

    def test_choice_confidence_bool_is_terminal(self):
        t = _transport_for({
            "decision": {"choice": "approve", "confidence": True},
        })
        with self.assertRaises(ProviderError):
            JevAdapter(api_key="<redacted>", transport=t).decide(
                _case_input(), "choice", _ctx())

if __name__ == "__main__":
    unittest.main()
