import sqlite3

import pytest
from fastapi import HTTPException

from app import main


@pytest.fixture
def lab(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB", tmp_path / "lab.sqlite3")
    main.setup()
    return main


def test_database_handle_closes_after_chat_and_rollback(lab):
    with lab.db() as conn:
        conn.execute("SELECT 1")
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")
    with pytest.raises(RuntimeError):
        with lab.db() as conn:
            conn.execute("INSERT INTO events(ts,mode,kind,content) VALUES(0,'agent','user','partial')")
            raise RuntimeError('interrupted')
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")
    assert not lab.events()['events']


def test_legacy_records_survive_migration_without_persona_guessing(lab):
    with sqlite3.connect(lab.DB) as conn:
        conn.execute("ALTER TABLE events DROP COLUMN agent_id")
        conn.execute("INSERT INTO events(ts,mode,kind,content) VALUES(0,'agent','user','old')")
    lab.setup()
    lab.setup()
    assert lab.events(mode="agent", persona=1)["events"] == []
    assert lab.events()["events"][0]["content"] == "old"


def test_persona_context_and_record_sources(lab, monkeypatch):
    seen = []
    def ollama(path, *args, **kwargs):
        if path == "/api/show":
            return {"capabilities":["completion"]}
        seen.append(kwargs["payload"]["messages"])
        return {"message":{"content":"answer"}}
    monkeypatch.setattr(lab, "request_ollama", ollama)
    def talk(persona, text):
        lab.chat(lab.ChatRequest(model="qwen3:4b", mode="agent", text=text, agent_id=persona, microphone=True))
    a, b = [lab.create_agent(lab.AgentRequest(name=n))["id"] for n in ["A","B"]]
    lab.add_memory(a,lab.MemoryRequest(source="hypothesis",content="likes pears"))
    assert lab.memories(b)["memories"] == []
    talk(a, "apples")
    talk(b, "bananas")
    talk(a, "again")
    assert "[hypothesis] likes pears" in seen[2][0]["content"]
    assert "likes pears" not in seen[1][0]["content"]
    assert "apples" not in [m["content"] for m in seen[1]]
    assert [m["content"] for m in seen[2]][1:] == ["apples","answer","again"]
    assert [e["source"] for e in lab.events(mode="agent",persona=b)["events"]] == ["microphone","model_output"]


@pytest.mark.parametrize("tag", ["qwen3:cloud","qwen3:8b-cloud","other:latest","qwen/remote"])
def test_disallow_cloud_and_foreign_models(tag):
    assert not main.local_model_tag(tag)


def test_detect_remote_alias_and_text_only_camera(lab, monkeypatch):
    for info in ({"remote_model":"qwen-large"}, {"capabilities":["completion"]}):
        monkeypatch.setattr(lab,"request_ollama",lambda *a,**kw: info)
        with pytest.raises(HTTPException) as err:
            lab.chat(lab.ChatRequest(model="qwen3:4b",text="What is visible?",image="/9j/"))
        assert err.value.status_code == 400
    assert lab.events()["events"] == []
