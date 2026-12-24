"""Saved generation must retain exclusive worker ownership after submit failures."""
import asyncio
import threading
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

import app
import library
from test_saved_local_generation import saved, generate, ID, SOURCE, SUMMARY


def test_failed_thread_start_does_not_save_unacknowledged_output(saved, monkeypatch):
    before = library.get(ID)
    original = app.pool._adjust_thread_count
    attempts = []

    def fail_first_start():
        attempts.append(True)
        if len(attempts) == 1:
            raise RuntimeError("thread startup failed after enqueue")
        original()

    monkeypatch.setattr(app.pool, "_adjust_thread_count", fail_first_start)
    client = TestClient(app.app)
    assert generate(client, "el").status_code == 503
    # Starting the next worker drains the actual executor's orphaned callback.
    app.pool.submit(lambda: None).result(timeout=5)
    assert saved == []
    assert library.get(ID) == before
    assert generate(client, "el").status_code == 200
    assert len(saved) == 1


def test_started_worker_keeps_slot_after_failed_acknowledgement(saved, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    futures = []
    original = app.pool.submit

    def model(segments, source_language=None):
        entered.set()
        assert release.wait(5)
        return SUMMARY

    def submit_then_raise(fn, *args):
        future = original(fn, *args)
        if not futures:
            futures.append(future)
            assert entered.wait(5)
            raise RuntimeError("acknowledgement failed after worker start")
        return future

    monkeypatch.setattr(app, "summarize_segments", model)
    monkeypatch.setattr(app.pool, "submit", submit_then_raise)
    client = TestClient(app.app)
    try:
        response = generate(client, "summary")
        assert response.status_code == 503
        acquired = app._saved_generation_slot.acquire(blocking=False)
        if acquired:
            app._saved_generation_slot.release()
        assert not acquired
        assert generate(client, "el").status_code == 429
        assert library.get(ID)["summary"] is None
    finally:
        release.set()
    assert futures[0].result(timeout=5)["summary"] == SUMMARY
    assert library.get(ID)["summary"] == SUMMARY
    assert generate(client, "el").status_code == 200
    assert library.get(ID)["segments"] == SOURCE


def test_cancelled_queued_generation_releases_slot_without_saving(saved):
    entered, release = threading.Event(), threading.Event()
    before = library.get(ID)

    def occupied():
        entered.set()
        assert release.wait(5)

    blocker = app.pool.submit(occupied)
    assert entered.wait(5)

    async def cancel_request():
        task = asyncio.create_task(app.generate_library_enhancement(
            ID, "el", before["updated_at"], SimpleNamespace(headers={})))
        try:
            async with asyncio.timeout(5):
                while app.pool._work_queue.qsize() == 0:
                    await asyncio.sleep(0.01)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            # wrap_future propagates cancellation to the concurrent future.
            await asyncio.sleep(0)
            acquired = app._saved_generation_slot.acquire(blocking=False)
            assert acquired
            app._saved_generation_slot.release()
        finally:
            if not task.done():
                task.cancel()

    try:
        asyncio.run(cancel_request())
    finally:
        release.set()
    blocker.result(timeout=5)
    app.pool.submit(lambda: None).result(timeout=5)
    assert library.get(ID) == before
    assert saved == []
    assert generate(TestClient(app.app), "el").status_code == 200
