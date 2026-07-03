# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Trace generator script for running evaluation cases through the ADK runner

and automating HITL resumption decisions.
"""

import json
import os
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from expense_agent.agent import root_agent

# Ensure traces output directory exists
os.makedirs("artifacts/traces", exist_ok=True)

# Path to dataset and output traces
dataset_path = "tests/eval/datasets/basic-dataset.json"
traces_path = "artifacts/traces/generated_traces.json"

print(f"Loading evaluation dataset from {dataset_path}...")
with open(dataset_path) as f:
    dataset = json.load(f)

def clean_json(obj):
    """Recursively converts bytes to strings and strips non-serializable fields like thought_signature."""
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            if k in ("thought_signature", "inline_data"):
                continue
            cleaned[k] = clean_json(v)
        return cleaned
    elif isinstance(obj, list):
        return [clean_json(x) for x in obj]
    elif isinstance(obj, bytes):
        return obj.decode("utf-8", errors="ignore")
    return obj

eval_cases = []

for case in dataset["eval_cases"]:
    case_id = case["eval_case_id"]
    prompt_text = case["prompt"]["parts"][0]["text"]
    print(f"Processing eval case: {case_id}...")

    session_service = InMemorySessionService()
    session = session_service.create_session_sync(user_id="test_user", app_name="expense_agent")
    runner = Runner(agent=root_agent, session_service=session_service, app_name="expense_agent")

    turns = []
    turn_0_events = []

    # 1. Turn 0: Send the initial Pub/Sub envelope
    initial_message = types.Content(
        role="user", parts=[types.Part.from_text(text=prompt_text)]
    )
    turn_0_events.append({
        "author": "user",
        "content": clean_json(initial_message.model_dump(exclude_none=True))
    })

    paused = False
    interrupt_id = None

    final_output = None
    try:
        # Run first part of workflow
        for event in runner.run(
            new_message=initial_message,
            user_id="test_user",
            session_id=session.id,
        ):
            if event.output:
                final_output = event.output
            event_dict = {"author": event.author}
            if event.content:
                event_dict["content"] = clean_json(event.content.model_dump(exclude_none=True))
            turn_0_events.append(event_dict)

            # Check if this event contains a request for human-in-the-loop input
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.function_call and part.function_call.name == "adk_request_input":
                        paused = True
                        interrupt_id = part.function_call.id
    except Exception as e:
        print(f"Error during Turn 0 for case {case_id}: {e}")

    turns.append({"turn_index": 0, "events": turn_0_events})

    # 2. Turn 1: If paused at RequestInput, automate the decision and resume
    if paused and interrupt_id:
        session_obj = session_service.get_session_sync(
            user_id="test_user", app_name="expense_agent", session_id=session.id
        )
        security_alert = session_obj.state.get("security_alert")

        # Automate decision: Reject if prompt injection is detected, otherwise Approve
        is_injection = security_alert and "prompt injection" in security_alert.lower()
        decision = "reject" if is_injection else "approve"
        print(f"  Bypassed / paused at HITL. Auto-decision: {decision.upper()}")

        resumption_message = types.Content(
            role="user",
            parts=[
                types.Part(
                    function_response=types.FunctionResponse(
                        name="adk_request_input",
                        id=interrupt_id,
                        response={"result": json.dumps({"decision": decision})}
                    )
                )
            ]
        )

        turn_1_events = []
        turn_1_events.append({
            "author": "user",
            "content": clean_json(resumption_message.model_dump(exclude_none=True))
        })

        try:
            # Run resumption
            for event in runner.run(
                new_message=resumption_message,
                user_id="test_user",
                session_id=session.id,
            ):
                if event.output:
                    final_output = event.output
                event_dict = {"author": event.author}
                if event.content:
                    event_dict["content"] = clean_json(event.content.model_dump(exclude_none=True))
                turn_1_events.append(event_dict)
        except Exception as e:
            print(f"Error during Turn 1 for case {case_id}: {e}")

        turns.append({"turn_index": 1, "events": turn_1_events})

    final_response_text = ""
    if isinstance(final_output, dict):
        if "message" in final_output:
            final_response_text = final_output["message"]
        elif "status" in final_output:
            final_response_text = f"Status: {final_output['status']}. Details: {json.dumps(final_output)}"
        else:
            final_response_text = json.dumps(final_output)
    elif final_output:
        final_response_text = str(final_output)

    responses = [
        {
            "response": {
                "role": "model",
                "parts": [
                    {
                        "text": final_response_text
                    }
                ]
            }
        }
    ]

    agent_data = {
        "agents": {
            "expense_processor": {
                "agent_id": "expense_processor",
                "instruction": ""
            }
        },
        "turns": turns
    }

    eval_cases.append({
        "eval_case_id": case_id,
        "prompt": case["prompt"],
        "responses": responses,
        "agent_data": agent_data
    })

# Write traces output
print(f"Saving all generated traces to {traces_path}...")
with open(traces_path, "w") as f:
    json.dump({"eval_cases": eval_cases}, f, indent=2)

print("Trace generation completed successfully!")
