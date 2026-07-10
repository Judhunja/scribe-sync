import json
import uuid
from datetime import datetime
import boto3
from botocore.exceptions import ClientError

# Initialize AWS clients
bedrock = boto3.client(service_name="bedrock-runtime", region_name="us-east-1")
dynamodb = boto3.resource(service_name="dynamodb", region_name="us-east-1")
table = dynamodb.Table("MeetingDevBot")

def generate_meeting_prep(title, objectives):
    print(f"Brainstorming agenda for: '{title}'...")
    
    prompt = f"""
    You are an encouraging leadership advisor and coach. 
    Generate an impactful meeting agenda and key talking points tailored to leaders based on the details below.
    
    Meeting Title: {title}
    Objectives: {objectives}
    
    Format the response cleanly as Markdown. Include:
    1. A 4-item concise Agenda with estimated time breakdowns.
    2. Three strategic "Power Talking Points" to help the team navigate the conversation and ensure the objectives are met smoothly.
    3. A warm, two-sentence encouragement to the leaders to bolster their morale, acknowledge their dedication, and get them excited for the meeting.
    """

    body = json.dumps({
        "inferenceConfig": {
            "maxTokens": 800,
            "temperature": 0.7
        },
        "messages": [
            {
                "role": "user",
                "content": [{"text": prompt}]
            }
        ]
    })

    try:
        response = bedrock.invoke_model(
            modelId="amazon.nova-micro-v1:0",
            contentType="application/json",
            accept="application/json",
            body=body
        )
        response_body = json.loads(response.get("body").read())
        return response_body["output"]["message"]["content"][0]["text"]
    except ClientError as e:
        print(f"Error calling Bedrock: {e}")
        return None

if __name__ == "__main__":
    print("=== ScribeSync Pre-Meeting Prep ===")
    sample_title = input("📝 Enter Meeting Title: ").strip()
    sample_objectives = input("🎯 Enter Meeting Objectives: ").strip()
    
    unique_meeting_id = f"meeting_{uuid.uuid4().hex[:6]}"
    
    generated_agenda = generate_meeting_prep(sample_title, sample_objectives)
    
    if generated_agenda:
        print("\n=== GENERATED AGENDA & TALKING POINTS ===")
        print(generated_agenda)
        print("==========================================\n")
        
        # Save it to our DynamoDB Table
        try:
            table.put_item(
                Item={
                    "meetingId": unique_meeting_id,
                    "title": sample_title,
                    "objectives": sample_objectives,
                    "agenda": generated_agenda,
                    "createdAt": datetime.utcnow().isoformat(),
                    "status": "PREP_COMPLETED"
                }
            )
            print(f"Saved! If you upload audio later, use this exact Meeting ID: {unique_meeting_id}")
        except Exception as e:
            print(f"Error saving to DynamoDB: {e}")