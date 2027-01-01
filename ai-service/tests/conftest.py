"""Keep tests away from the real settings and data."""
import os
import tempfile

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="assistant-tests-")
os.environ["INTERNAL_KEY"] = "test"
os.environ["QDRANT_URL"] = ""
