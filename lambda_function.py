import json
import urllib.parse
import boto3
import uuid

s3_client = boto3.client('s3')
transcribe_client = boto3.client('transcribe')
bedrock_client = boto3.client('bedrock-runtime')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('MeetingDevBot')

def lambda_handler(event, context):
    bucket = event['Records'][0]['s3']['bucket']['name']
    key = urllib.parse.unquote_plus(event['Records'][0]['s3']['object']['key'], encoding='utf-8')
    
    print(f"File detected: {key} in bucket {bucket}")
    filename = key.split('/')[-1]
    
    # --- SCENARIO A: Audio File Uploaded ---
    if key.startswith('audio/') and (key.endswith('.mp3') or key.endswith('.wav') or key.endswith('.m4a')):
        # Extract the meeting_id component embedded by our upload script
        # audio/meeting-transcribe-meeting_12345.m4a -> meeting-transcribe-meeting_12345
        job_name = filename.rsplit('.', 1)[0]
        file_uri = f"s3://{bucket}/{key}"
        
        print(f"Starting transcription job: {job_name}")
        transcribe_client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={'MediaFileUri': file_uri},
            MediaFormat=key.split('.')[-1],
            LanguageCode='en-US',
            OutputBucketName=bucket,
            OutputKey=f"transcripts/{job_name}.json"
        )
        return {"status": "Transcription Started"}

    # --- SCENARIO B: Transcript JSON File Ready ---
    elif key.startswith('transcripts/') and key.endswith('.json'):
        print("Transcript file ready! Processing payload...")
        
        # Pull meeting ID from file context
        meeting_id = filename.replace("meeting-transcribe-", "").replace(".json", "")
        
        # Fetch the pre-existing title and objectives you logged
        print(f"Fetching context for meeting ID: {meeting_id}")
        db_response = table.get_item(Key={'meetingId': meeting_id})
        meeting_item = db_response.get('Item', {})
        meeting_title = meeting_item.get('title', 'Student Leadership Sync')
        meeting_objectives = meeting_item.get('objectives', 'Collaborate and sync up on organizational goals.')
        
        # 1. Fetch transcript text from S3
        response = s3_client.get_object(Bucket=bucket, Key=key)
        transcript_data = json.loads(response['Body'].read().decode('utf-8'))
        full_transcript = transcript_data['results']['transcripts'][0]['transcript']
        
        # 2. Empathetic Adaptive Student Advisor Prompt
        prompt = f"""
        You are ScribeSync, an empathetic, supportive, and insightful leadership coach and advisor. 
        Analyze the provided meeting transcript to check if the leaders met their goals, and provide insights while remaining deeply encouraging.
        
        --- MEETING DATA ---
        Meeting Title: {meeting_title}
        Intended Objectives: {meeting_objectives}
        
        --- MEETING TRANSCRIPT ---
        {full_transcript}
        
        --- OUTPUT REQUIREMENTS ---
        Format your response cleanly in Markdown using these specific headers:
        
        ### Meeting Reflection
        (Provide a warm summary of what the team discussed and the general energy of the meeting, and also the ideas presented during the meeting.)
        
        ### Objective Progress Check
        (Detail what was accomplished vs. what still needs work, specifically mapping back to the intended objectives: '{meeting_objectives}'. Be constructive, supportive, and understanding.)
        
        ### Key Decisions Made
        (List any final choices or structural agreements the leaders settled on.)
        
        ### Action Items & Next Steps
        (Bullet points formatted as: **[Task]** - Assignee.
        
        ### Words of Encouragement
        (Write a meaningful 2-3 sentence personalized message to the leaders to bolster their morale, acknowledge their hard work balancing academics with leadership, and inspire them to execute their next steps.)
        """
        
        body = json.dumps({
            "inferenceConfig": {"maxTokens": 1200, "temperature": 0.4},
            "messages": [{"role": "user", "content": [{"text": prompt}]}]
        })
        
        print(f"Calling Bedrock to analyze '{meeting_title}'...")
        bedrock_response = bedrock_client.invoke_model(
            modelId="amazon.nova-micro-v1:0",
            contentType="application/json",
            accept="application/json",
            body=body
        )
        
        response_body = json.loads(bedrock_response.get("body").read())
        ai_analysis = response_body["output"]["message"]["content"][0]["text"]
        
        # 3. Update the existing record securely
        print(f"Updating DynamoDB insights for ID: {meeting_id}")
        table.update_item(
            Key={'meetingId': meeting_id},
            UpdateExpression="SET transcript = :t, analysis = :a, #s = :status",
            ExpressionAttributeNames={'#s': 'status'},
            ExpressionAttributeValues={
                ':t': full_transcript,
                ':a': ai_analysis,
                ':status': 'PROCESSED'
            }
        )
        return {"status": f"Success, {meeting_title} updated!"}
        
    return {"status": "No actions needed"}