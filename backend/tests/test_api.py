"""Tests de l'API de bout en bout, avec moteur TTS factice (aucun modèle requis).

Note : avec TestClient, les BackgroundTasks s'exécutent avant le retour de la
requête — le job est donc terminé dès que POST /api/generate répond.
"""

import io

from fastapi.testclient import TestClient

VALID_TEXT = "Bonjour le monde. Ceci est une phrase de test. " * 10


def _generate(client: TestClient, **overrides: object) -> dict:
    data: dict[str, object] = {"text": VALID_TEXT, "voice": "fake-fr", "speed": "1.0"}
    data.update(overrides)
    files = data.pop("files", None)
    response = client.post("/api/generate", data=data, files=files)
    return {"response": response, "json": response.json() if response.content else {}}


def test_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["engine"] == "fake"
    assert body["voices"] == 2
    assert body["max_text_chars"] == 5_000  # limites exposées au frontend
    assert body["max_upload_mb"] == 1


def test_list_voices(client: TestClient) -> None:
    response = client.get("/api/voices")
    assert response.status_code == 200
    voices = response.json()
    assert {voice["id"] for voice in voices} == {"fake-fr", "fake-en"}
    assert voices[0]["language"]


def test_generate_from_text_full_flow(client: TestClient) -> None:
    result = _generate(client)
    assert result["response"].status_code == 202
    job_id = result["json"]["job_id"]

    status = client.get(f"/api/status/{job_id}").json()
    assert status["status"] == "done"
    assert status["progress"] == 100
    assert status["error"] is None
    assert status["result"]["characters"] == len(VALID_TEXT.strip())
    assert status["result"]["duration_seconds"] > 0

    audio = client.get(status["result"]["audio_url"])
    assert audio.status_code == 200
    assert audio.headers["content-type"] == "audio/wav"
    assert len(audio.content) > 44  # plus gros qu'un en-tête WAV


def test_generate_from_txt_file(client: TestClient) -> None:
    files = {"file": ("note.txt", io.BytesIO(b"Bonjour depuis un fichier."), "text/plain")}
    result = _generate(client, text="", files=files)
    assert result["response"].status_code == 202

    status = client.get(f"/api/status/{result['json']['job_id']}").json()
    assert status["status"] == "done"
    assert status["result"]["audio_url"].startswith("/api/audio/")


def test_generate_requires_some_input(client: TestClient) -> None:
    result = _generate(client, text="   ")
    assert result["response"].status_code == 400
    assert "texte ou un fichier" in result["json"]["detail"]


def test_generate_rejects_text_and_file_together(client: TestClient) -> None:
    files = {"file": ("note.txt", io.BytesIO(b"contenu"), "text/plain")}
    result = _generate(client, files=files)
    assert result["response"].status_code == 400


def test_generate_rejects_unknown_voice(client: TestClient) -> None:
    result = _generate(client, voice="voix-inexistante")
    assert result["response"].status_code == 400
    assert "Voix inconnue" in result["json"]["detail"]


def test_generate_rejects_invalid_speed(client: TestClient) -> None:
    result = _generate(client, speed="3.5")
    assert result["response"].status_code == 400
    assert "vitesse" in result["json"]["detail"].lower()


def test_generate_rejects_unsupported_extension(client: TestClient) -> None:
    files = {"file": ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream")}
    result = _generate(client, text="", files=files)
    assert result["response"].status_code == 400
    assert "Format non supporté" in result["json"]["detail"]


def test_generate_rejects_oversized_text(client: TestClient) -> None:
    result = _generate(client, text="a" * 6_000)  # max_text_chars = 5 000 dans les tests
    assert result["response"].status_code == 400
    assert "Texte trop long" in result["json"]["detail"]


def test_generate_rejects_oversized_file(client: TestClient) -> None:
    files = {"file": ("gros.txt", io.BytesIO(b"a" * (2 * 1024 * 1024)), "text/plain")}
    result = _generate(client, text="", files=files)  # max_upload_mb = 1 dans les tests
    assert result["response"].status_code == 400
    assert "volumineux" in result["json"]["detail"]


def test_status_unknown_job_returns_404(client: TestClient) -> None:
    assert client.get("/api/status/inconnu").status_code == 404


def test_audio_rejects_path_traversal(client: TestClient) -> None:
    assert client.get("/api/audio/..%2Fsecret.txt").status_code in (400, 404)
    assert client.get("/api/audio/.hidden").status_code == 400


def test_history_lifecycle(client: TestClient) -> None:
    job_id = _generate(client)["json"]["job_id"]
    assert client.get(f"/api/status/{job_id}").json()["status"] == "done"

    items = client.get("/api/history").json()
    assert len(items) == 1
    assert items[0]["id"] == job_id
    assert items[0]["voice"] == "fake-fr"
    assert items[0]["audio_url"].startswith("/api/audio/")

    assert client.delete(f"/api/history/{job_id}").status_code == 204
    assert client.get("/api/history").json() == []
    assert client.get(f"/api/audio/{items[0]['filename']}").status_code == 404
    assert client.delete(f"/api/history/{job_id}").status_code == 404
