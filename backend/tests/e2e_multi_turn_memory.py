import httpx
import time
import sys
import uuid
import os
import json

API_BASE_URL = "http://localhost:8000/api/v1"
BIRD_IMAGE_PATH = r"c:\Users\alwin\Multi-Modal AI Assistant\backend\bird_red.png"

def run_e2e_multi_turn_memory():
    print("==================================================")
    print("STARTING E2E MULTI-TURN VISUAL CONTEXT MEMORY TESTS")
    print("==================================================")

    if not os.path.exists(BIRD_IMAGE_PATH):
        print(f"Error: Bird image not found at {BIRD_IMAGE_PATH}")
        sys.exit(1)

    client = httpx.Client(timeout=45.0)

    # 1. Register User
    username = f"e2e_memory_{uuid.uuid4().hex[:8]}"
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
        json={"title": "E2E Visual Memory Thread"},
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
                break
        time.sleep(2)
    assert completed, "Image analysis timed out!"

    # 6. Run Multi-Turn Interactions
    
    # --- TURN 1: User asks "What animal is in this image?" with Image Attached ---
    print("\n[TURN 1] User: 'What animal is in this image?' (+ Image)")
    
    # A. Save user message to database
    msg1_resp = client.post(
        f"{API_BASE_URL}/messages",
        json={
            "conversation_id": conv_id,
            "role": "user",
            "content": "What animal is in this image?",
            "image_upload_ids": [upload_id]
        },
        headers=headers
    )
    assert msg1_resp.status_code == 201
    
    # B. Execute Decision Engine
    exec1_resp = client.post(
        f"{API_BASE_URL}/decision/execute",
        json={
            "query": "What animal is in this image?",
            "conversation_id": conv_id,
            "image_upload_ids": [upload_id]
        },
        headers=headers
    )
    assert exec1_resp.status_code == 200
    res1 = exec1_resp.json()
    answer1 = res1["final_response"]["answer"]
    print(f"  Assistant response: \"{answer1}\"")
    assert "bird" in answer1.lower()
    
    # C. Save assistant reply to database
    msg_asst1 = client.post(
        f"{API_BASE_URL}/messages",
        json={
            "conversation_id": conv_id,
            "role": "assistant",
            "content": answer1
        },
        headers=headers
    )
    assert msg_asst1.status_code == 201

    # --- TURN 2: User asks "What species of bird is this?" WITHOUT Image Attached ---
    print("\n[TURN 2] User: 'What species of bird is this?' (No Image)")
    
    # A. Save user message to database
    msg2_resp = client.post(
        f"{API_BASE_URL}/messages",
        json={
            "conversation_id": conv_id,
            "role": "user",
            "content": "What species of bird is this?",
            "image_upload_ids": []
        },
        headers=headers
    )
    assert msg2_resp.status_code == 201
    
    # B. Execute Decision Engine
    exec2_resp = client.post(
        f"{API_BASE_URL}/decision/execute",
        json={
            "query": "What species of bird is this?",
            "conversation_id": conv_id,
            "image_upload_ids": []  # Empty! Resolves from history
        },
        headers=headers
    )
    assert exec2_resp.status_code == 200
    res2 = exec2_resp.json()
    answer2 = res2["final_response"]["answer"]
    print(f"  Assistant response: \"{answer2}\"")
    assert "cardinal" in answer2.lower()
    assert "please upload an image" not in answer2.lower()
    
    # C. Save assistant reply to database
    msg_asst2 = client.post(
        f"{API_BASE_URL}/messages",
        json={
            "conversation_id": conv_id,
            "role": "assistant",
            "content": answer2
        },
        headers=headers
    )
    assert msg_asst2.status_code == 201

    # --- TURN 3: User asks "What colors can you see?" WITHOUT Image Attached ---
    print("\n[TURN 3] User: 'What colors can you see?' (No Image)")
    msg3_resp = client.post(
        f"{API_BASE_URL}/messages",
        json={
            "conversation_id": conv_id,
            "role": "user",
            "content": "What colors can you see?",
            "image_upload_ids": []
        },
        headers=headers
    )
    assert msg3_resp.status_code == 201
    
    exec3_resp = client.post(
        f"{API_BASE_URL}/decision/execute",
        json={
            "query": "What colors can you see?",
            "conversation_id": conv_id,
            "image_upload_ids": []
        },
        headers=headers
    )
    assert exec3_resp.status_code == 200
    res3 = exec3_resp.json()
    answer3 = res3["final_response"]["answer"]
    print(f"  Assistant response: \"{answer3}\"")
    assert "red" in answer3.lower()

    # --- TURN 4: User asks "Describe its surroundings." WITHOUT Image Attached ---
    print("\n[TURN 4] User: 'Describe its surroundings.' (No Image)")
    msg4_resp = client.post(
        f"{API_BASE_URL}/messages",
        json={
            "conversation_id": conv_id,
            "role": "user",
            "content": "Describe its surroundings.",
            "image_upload_ids": []
        },
        headers=headers
    )
    assert msg4_resp.status_code == 201
    
    exec4_resp = client.post(
        f"{API_BASE_URL}/decision/execute",
        json={
            "query": "Describe its surroundings.",
            "conversation_id": conv_id,
            "image_upload_ids": []
        },
        headers=headers
    )
    assert exec4_resp.status_code == 200
    res4 = exec4_resp.json()
    answer4 = res4["final_response"]["answer"]
    print(f"  Assistant response: \"{answer4}\"")
    assert len(answer4) > 10

    # --- TURN 5: User asks unrelated text query "What is the capital of France?" WITHOUT Image ---
    print("\n[TURN 5] User: 'What is the capital of France?' (No Image)")
    msg5_resp = client.post(
        f"{API_BASE_URL}/messages",
        json={
            "conversation_id": conv_id,
            "role": "user",
            "content": "What is the capital of France?",
            "image_upload_ids": []
        },
        headers=headers
    )
    assert msg5_resp.status_code == 201
    
    exec5_resp = client.post(
        f"{API_BASE_URL}/decision/execute",
        json={
            "query": "What is the capital of France?",
            "conversation_id": conv_id,
            "image_upload_ids": []
        },
        headers=headers
    )
    assert exec5_resp.status_code == 200
    res5 = exec5_resp.json()
    answer5 = res5["final_response"]["answer"]
    print(f"  Assistant response: \"{answer5}\"")
    # Should NOT append image visual details
    assert "cardinal" not in answer5.lower()
    assert "depicts" not in answer5.lower()

    # 7. Cleanup conversation
    del_resp = client.delete(f"{API_BASE_URL}/conversations/{conv_id}", headers=headers)
    assert del_resp.status_code == 200
    print("\nConversation cleaned up.")
    print("==================================================")
    print("ALL MULTI-TURN VISUAL CONTEXT TESTS COMPLETED SUCCESSFULLY!")
    print("==================================================")

if __name__ == "__main__":
    run_e2e_multi_turn_memory()
