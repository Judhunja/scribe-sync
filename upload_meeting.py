import os
import uuid
from datetime import datetime
import boto3

s3_client = boto3.client('s3', region_name='us-east-1')
dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
table = dynamodb.Table('MeetingDevBot')

MY_BUCKET = "my-meeting-dev-bot-bucket"

def start_scribe_sync():
    print("=== Welcome to ScribeSync Post-Meeting Uploader ===")
    
    existing_id = input("Paste existing Meeting ID (Leave blank to create a new record): ").strip()
    audio_path = input("Path to your audio file (e.g., meeting.m4a): ").strip()
    
    if not os.path.exists(audio_path):
        print(f"File not found at path: {audio_path}")
        return

    file_extension = audio_path.split('.')[-1]

    if existing_id:
        meeting_id = existing_id
        print(f"Linking audio to existing record: {meeting_id}")
        table.update_item(
            Key={'meetingId': meeting_id},
            UpdateExpression="SET #s = :status",
            ExpressionAttributeNames={'#s': 'status'},
            ExpressionAttributeValues={':status': 'AWAITING_TRANSCRIPT'}
        )
    else:
        meeting_id = f"meeting_{uuid.uuid4().hex[:6]}"
        title = input("Enter New Meeting Title: ").strip()
        objectives = input("Enter New Meeting Objectives: ").strip()
        
        print(f"Creating a brand new meeting record: {meeting_id}")
        table.put_item(
            Item={
                "meetingId": meeting_id,
                "title": title,
                "objectives": objectives,
                "status": "AWAITING_TRANSCRIPT",
                "createdAt": datetime.utcnow().isoformat()
            }
        )

    # The S3 Key uses the exact template our Lambda function relies on to extract the ID
    s3_key = f"audio/meeting-transcribe-{meeting_id}.{file_extension}"
    
    print(f"Uploading {audio_path} to ScribeSync S3 Storage...")
    try:
        s3_client.upload_file(audio_path, MY_BUCKET, s3_key)
        print(f"Upload Complete! ScribeSync is processing the transcription & analysis in the background.")
        print(f"Monitor this processing ID: {meeting_id}")
    except Exception as e:
        print(f"Upload failed: {e}")

if __name__ == "__main__":
    start_scribe_sync()