import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))  # noqa: E402

import runpy  # noqa: E402
runpy.run_module("apps.dbms_assistant.ui", run_name="__main__")
