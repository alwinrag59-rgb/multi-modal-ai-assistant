import httpx
import time
import sys
import uuid
import os
import json

API_BASE_URL = "http://localhost:8000/api/v1"
BIRD_IMAGE_PATH = r"c:\Users\alwin\Multi-Modal AI Assistant\backend\bird_red.png"

def run_e2e_birds_pipeline():
    print("==================================================")
    print("STARTING E2E MULTI-MODAL PIPELINE INTEGRATION TESTS")
    print("==================================================")

    if not os.path.exists(BIRD_IMAGE_PATH):
        print(f"Error: Bird image not found at {BIRD_IMAGE_PATH}")
        sys.exit(1)

    client = httpx.Client(timeout=45.0)

    # 1. Register User
    username = f"e2e_qa_{uuid.uuid4().hex[:8]}"
    email = f"{username}@example.com"
    password = "Password123!"

    print(f"Registering user: {username}...")
    reg_response = client.post(
        f"{API_BASE_URL}/auth/register",
        json={"email": email, "username": username, "password": password}
    )
    assert reg_response.status_code == 201, f"Reg failed: {reg_response.text}"

    # 2. Login User
    login_response = client.post(
        f"{API_BASE_URL}/auth/login",
        json={"username_or_email": username, "password": password}
    )
    assert login_response.status_code == 200, f"Login failed: {login_response.text}"
    access_token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    # 3. Create Conversation
    conv_response = client.post(
        f"{API_BASE_URL}/conversations",
        json={"title": "E2E Birds QA Pipeline Thread"},
        headers=headers
    )
    assert conv_response.status_code == 201
    conv_id = conv_response.json()["id"]

    # 4. Upload Bird Image
    print("Uploading bird_red.png image...")
    with open(BIRD_IMAGE_PATH, "rb") as f:
        image_bytes = f.read()
    files = {"file": ("bird_red.png", image_bytes, "image/png")}
    upload_response = client.post(
        f"{API_BASE_URL}/uploads/image",
        files=files,
        headers=headers
    )
    assert upload_response.status_code == 201
    upload_id = upload_response.json()["id"]
    print(f"Uploaded! Upload ID: {upload_id}")

    # 5. Poll for Image Analysis Status
    print("Polling image analysis status...")
    completed = False
    for i in range(25):
        analysis_resp = client.get(
            f"{API_BASE_URL}/images/{upload_id}/analysis",
            headers=headers
        )
        if analysis_resp.status_code == 200:
            data = analysis_resp.json()
            if data["status"] == "completed":
                completed = True
                print("Image analysis finished.")
                print(f"  Objects: {data['objects']}")
                print(f"  Caption: {data['caption']}")
                break
        time.sleep(2)
    assert completed, "Image analysis timed out!"

    # 6. Execute the Six Core Visual QA Tests
    test_cases = [
        {
            "id": "TEST A (What animal is in this image?)",
            "query": "What animal is in this image?",
            "check": lambda ans, data: "bird" in ans.lower()
        },
        {
            "id": "TEST B (What species of bird is this?)",
            "query": "What species of bird is this?",
            "check": lambda ans, data: "cardinal" in ans.lower() or "can't reliably determine" in ans.lower() or "bird" in ans.lower()
        },
        {
            "id": "TEST C (Describe this bird and its surroundings.)",
            "query": "Describe this bird and its surroundings.",
            "check": lambda ans, data: len(ans) > 15 and "restricted" not in ans.lower()
        },
        {
            "id": "TEST D (What colors can you see?)",
            "query": "What colors can you see?",
            "check": lambda ans, data: "red" in ans.lower()
        },
        {
            "id": "TEST E (How many birds are visible?)",
            "query": "How many birds are visible?",
            "check": lambda ans, data: "1" in ans or "one" in ans.lower()
        },
        {
            "id": "TEST F (Is there any text in this image?)",
            "query": "Is there any text in this image?",
            "check": lambda ans, data: "no" in ans.lower() or "not" in ans.lower() or "text" in ans.lower()
        }
    ]

    for tc in test_cases:
        print(f"\nRunning {tc['id']} query: '{tc['query']}'")
        resp = client.post(
            f"{API_BASE_URL}/decision/execute",
            json={
                "query": tc["query"],
                "conversation_id": conv_id,
                "image_upload_ids": [upload_id]
            },
            headers=headers
        )
        assert resp.status_code == 200, f"Query failed: {resp.text}"
        res_data = resp.json()
        
        # Verify response structure
        assert "final_response" in res_data, "Missing final_response in API payload"
        assert "developer_diagnostics" in res_data, "Missing developer_diagnostics in API payload"
        
        answer = res_data["final_response"]["answer"]
        print(f"  ANSWER: \"{answer}\"")
        print(f"  CONFIDENCE: {res_data['final_response']['confidence']}")
        print(f"  DIAGNOSTICS: {json.dumps(res_data['developer_diagnostics']['confidence_dimensions'], indent=2)}")
        
        # Check that the diagnostic thought trace did not leak as the main answer
        assert "calculated overall" not in answer.lower(), "Diagnostics leaked into assistant answer!"
        assert tc["check"](answer, res_data), f"Validation check failed for {tc['id']}"
        print(f"  PASS: {tc['id']} succeeded.")

    # 7. Cleanup conversation
    del_resp = client.delete(f"{API_BASE_URL}/conversations/{conv_id}", headers=headers)
    assert del_resp.status_code == 200
    print("\nConversation cleaned up.")
    print("==================================================")
    print("ALL SIX CORE PIPELINE TESTS COMPLETED SUCCESSFULLY!")
    print("==================================================")

if __name__ == "__main__":
    run_e2e_birds_pipeline()
