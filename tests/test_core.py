from file_search_assistant.chunker import TextChunker
from file_search_assistant.database import Database


def test_chunker_bounds_and_empty_input():
    chunker = TextChunker(100, 20)
    chunks = chunker.split("A sentence about a database.\n\n" + "normalization " * 40)
    assert chunks
    assert all(0 < len(chunk) <= 100 for chunk in chunks)
    assert chunker.split("  \n ") == []


def test_users_and_history_are_isolated(tmp_path):
    db = Database(tmp_path / "test.sqlite3")
    alice = db.signup("Alice", "alice@example.test", "a-long-test-password")
    bob = db.signup("Bob", "bob@example.test", "another-test-password")
    assert db.authenticate("ALICE@example.test", "a-long-test-password")["id"] == alice
    assert db.authenticate("alice@example.test", "wrong-password") is None
    db.add_history(alice, "database normalization", 2)
    assert len(db.history(alice)) == 1
    assert db.history(bob) == []

