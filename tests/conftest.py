import os
import tempfile

# Use a throwaway database file so tests never touch the real quizarena.db.
TEST_DB = os.path.join(tempfile.gettempdir(), "quizarena_test.db")
if os.path.exists(TEST_DB):
    os.remove(TEST_DB)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
