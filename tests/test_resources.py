import copy
import unittest

from cee.resources import ResourceDenied, preflight

WORKFLOW=".github/workflows/cee-benchmark.yml"
def sample():
    return {WORKFLOW: {
        "name":"Fixture benchmark",
        "on":{"workflow_dispatch":None,"push":{"paths":[WORKFLOW,"benchmark.py","requirements.txt"]}},
        "permissions":{"contents":"read"},
        "concurrency":{"group":"cee-benchmark","cancel-in-progress":True},
        "jobs":{"benchmark":{"runs-on":"ubuntu-latest","timeout-minutes":10,"steps":[
            {"uses":"actions/checkout@v4"},
            {"uses":"actions/setup-python@v5","with":{"python-version":"3.13"}},
            {"name":"Install pinned dependencies","run":"python -m pip install -r requirements.txt"},
            {"name":"Run VTracer comparison","run":"python benchmark.py"},
            {"name":"Save results","if":"always()","uses":"actions/upload-artifact@v4",
             "with":{"name":"cee-vie-report","path":"results/","retention-days":3,"if-no-files-found":"warn"}},
        ]}}
    }}

OK={"repository":"jmvargasdev/cloud-execution-engine","visibility":"public",
    "pending_or_running":0,"standard_free_confirmed":True}
class ResourceTests(unittest.TestCase):
    def test_policy_compliant(self):
        d=preflight(sample(),**OK)
        self.assertEqual((d["timeout_minutes"],d["maximum_active_runs"],d["retention_days"]),(10,1,3))
        self.assertFalse(d["periodic_github_trigger"])

    def test_unknown_budget_and_busy_rejected(self):
        for key,val in [("standard_free_confirmed",False),("standard_free_confirmed",1),
                        ("visibility","private"),("pending_or_running",1),
                        ("pending_or_running",None),("pending_or_running",False),
                        ("repository","other/example")]:
            with self.subTest(key=key,value=val):
                with self.assertRaises(ResourceDenied):
                    preflight(sample(),**dict(OK,**{key:val}))

    def test_workflow_drift_rejected(self):
        for label, f in [
            ("cron",lambda w:w["on"].update(schedule=[])),
            ("manual_inputs",lambda w:w["on"].update(workflow_dispatch={"inputs":{}})),
            ("unrestricted_push",lambda w:w["on"].update(push=None)),
            ("write_token",lambda w:w.update(permissions={"contents":"write"})),
            ("different_group",lambda w:w["concurrency"].update(group="other")),
            ("additional_job",lambda w:w["jobs"].update(other={})),
            ("runner",lambda w:w["jobs"]["benchmark"].update({"runs-on":"custom"})),
            ("timeout",lambda w:w["jobs"]["benchmark"].update({"timeout-minutes":11})),
            ("bool_timeout",lambda w:w["jobs"]["benchmark"].update({"timeout-minutes":True})),
            ("extra_step",lambda w:w["jobs"]["benchmark"]["steps"].append({"run":"unreviewed"})),
            ("retention",lambda w:w["jobs"]["benchmark"]["steps"][-1]["with"].update({"retention-days":4})),
        ]:
            with self.subTest(label=label):
                d=sample()
                f(d[WORKFLOW])
                with self.assertRaises(ResourceDenied):
                    preflight(d,**OK)
    def test_other_workflow_rejected(self):
        w=sample()
        w[".github/workflows/other.yml"]=copy.deepcopy(w[WORKFLOW])
        with self.assertRaisesRegex(ResourceDenied,"workflow_inventory_denied"):
            preflight(w,**OK)
