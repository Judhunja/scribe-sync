# Weekend Productivity Challenge: ScribeSync

**Tag:** #productivity

ScribeSync is an AI-powered meeting preparation and analysis tool designed to help student leaders and busy professionals maximize their meeting efficiency. By bridging the gap between pre-meeting prep and post-meeting reflection, ScribeSync ensures that objectives are clear before a meeting starts and that action items, decisions, and progress are accurately captured once it ends.

---

## Vision & What the App Does

Many student organizations, non-profits, and remote teams struggle with **meeting fatigue** and **operational drift**. Meetings are frequently scheduled without clear agendas, and once they conclude, critical decisions and action items are lost in translation because nobody wants to take manual notes. 

**ScribeSync** solves this problem through a two-phase, AI-driven workflow:

1. **Pre-Meeting Prep**: Before the meeting, the organizer inputs the title and target objectives into the CLI tool (`generate_agenda.py`). ScribeSync calls Amazon Bedrock (using the fast and cost-effective `amazon.nova-micro-v1:0` model) to instantly brainstorm a structured, time-blocked agenda, three strategic "Power Talking Points," and a warm, personalized encouragement message to get the team aligned and motivated. This is saved to Amazon DynamoDB under a unique `meetingId`.
2. **Post-Meeting Insights**: Once the meeting ends, the user uploads their meeting audio (MP3, WAV, or M4A) via the upload utility (`upload_meeting.py`). This links to the existing `meetingId` and uploads the audio to Amazon S3. The upload triggers a serverless pipeline:
   - **Amazon Transcribe** converts the audio into a written transcript.
   - **AWS Lambda** detects the new transcript, queries DynamoDB for the original meeting goals, and asks **Amazon Bedrock (Nova Micro)** to analyze the transcript.
   - Bedrock generates an empathetic reflection, checks progress against objectives, extracts key decisions, outlines action items with assignees, and writes a meaningful note of encouragement.
   - The final report is saved back to DynamoDB under the same meeting record for easy access.

---

## How I Built It

I built ScribeSync using a serverless Python stack on AWS to ensure maximum scalability, zero idle costs, and fast iteration.

### Key Architectural Decisions
- **The LLM Choice (`amazon.nova-micro-v1:0`)**: I chose Amazon Bedrock's Nova Micro model because it provides exceptional reasoning speed, low latency, and is highly cost-effective. It performed wonderfully in structuring clean Markdown agendas and reading raw transcripts to find decisions and tasks.
- **State Preservation in DynamoDB**: Rather than passing context through complex API flows, I created a single table (`MeetingDevBot`) keyed on `meetingId`. This allowed me to separate the prep phase (synchronous CLI generation) and the review phase (asynchronous S3/Transcribe pipeline) while keeping the data unified.
- **Prefix-Driven Serverless Coordination**: I designed a single AWS Lambda function (`MeetingProcessor`) triggered by different directories inside the S3 bucket. Depending on whether the file uploaded is an audio track under `audio/` or a transcription JSON under `transcripts/`, the Lambda routes the logic appropriately.

### Challenges Encountered & How We Overcame Them
- **Handling Long Asynchronous Transcriptions**: Transcribing audio takes time. If the Lambda function waited synchronously for Amazon Transcribe to finish, it would quickly hit the Lambda timeout limits and run up massive execution bills.
  - *Solution*: I decoupled the flow. Lambda starts the transcription job and exits immediately (Scenario A). I configured Amazon Transcribe to output its results to `transcripts/` in the same S3 bucket. I set up S3 Event Notifications to trigger the Lambda a second time once the transcript file was created (Scenario B). This event-driven loop keeps execution times minimal.
- **Binding Transcripts to Original Objectives**: Since Amazon Transcribe runs asynchronously and outputs a separate JSON file, how does the Lambda know which meeting goals to compare the transcript against?
  - *Solution*: I embedded the unique `meetingId` into the filenames themselves. When uploading audio, it is named `audio/meeting-transcribe-{meetingId}.mp3`. Transcribe outputs the result to `transcripts/meeting-transcribe-{meetingId}.json`. The Lambda parses the filename to extract the `meetingId`, fetches the corresponding item from DynamoDB, and compares the transcript against the original objectives.

---

## AWS Services Used & Architecture Overview

ScribeSync is fully integrated with AWS serverless services:
- **Amazon S3**: Acts as the media and transcription storage hub.
- **Amazon Transcribe**: Automatically converts uploaded MP3/WAV/M4A audio to JSON transcripts.
- **Amazon Bedrock (Nova Micro)**: Drives the intelligence behind both the pre-meeting prep and the post-meeting analysis.
- **AWS Lambda**: Orchestrates the serverless lifecycle.
- **Amazon DynamoDB**: Serves as the persistent database for meeting metadata, agendas, transcripts, and final reflections.

### Architecture Diagrams

#### 1. Pre-Meeting Prep Phase
```mermaid
sequenceDiagram
    actor User as Student Leader (CLI)
    participant Bedrock as Amazon Bedrock (Nova Micro)
    participant DB as Amazon DynamoDB (MeetingDevBot)

    User->>Bedrock: Input Title & Objectives (Request Agenda)
    Bedrock-->>User: Returns Agenda, Power Talking Points & Encouragement
    User->>DB: Save Prep Metadata & Agenda under meetingId (status: PREP_COMPLETED)
```

#### 2. Meeting & Post-Meeting Analysis Phase
```mermaid
flowchart TD
    subgraph CLI Tool
        Upload[upload_meeting.py]
    end

    subgraph AWS Cloud
        S3Bucket[Amazon S3 Bucket]
        Lambda[AWS Lambda: MeetingProcessor]
        Transcribe[Amazon Transcribe]
        Bedrock[Amazon Bedrock]
        DynamoDB[(Amazon DynamoDB: MeetingDevBot)]
    end

    Upload -->|1. Update DB Status| DynamoDB
    Upload -->|2. Upload Audio File| S3Bucket

    S3Bucket -->|3. s3:ObjectCreated under audio/| Lambda
    Lambda -->|4. Start Transcription Job| Transcribe
    
    Transcribe -->|5. Write JSON Transcript| S3Bucket
    S3Bucket -->|6. s3:ObjectCreated under transcripts/| Lambda
    
    Lambda -->|7. Fetch Title & Objectives| DynamoDB
    Lambda -->|8. Request Analysis with Transcript| Bedrock
    Bedrock -->|9. Return Reflection & Action Items| Lambda
    Lambda -->|10. Update Record with Analysis| DynamoDB
```

---

## What I Learned

During the Weekend Productivity Challenge, I gathered several key takeaways:
1. **Nova Micro's Efficiency**: The `amazon.nova-micro-v1:0` model is incredibly powerful for its size. It was able to parse long meeting transcripts and identify subtle details, action items, and structural agreements with near-instant response times.
2. **Stateless Coordination patterns**: I learned how to build self-contained, event-driven loops by encoding metadata inside S3 keys. This reduced the architectural complexity by removing the need for a state machine (like AWS Step Functions) for simple, linear pipelines.
3. **Empathetic AI Design**: Prompting the LLM as an "empathetic leadership advisor" rather than a dry summarization tool resulted in much more engaging summaries, which helps boost team morale.

---

## Project Structure

Here is how the repository is structured:
```text
.
├── README.md               # Hackathon article and documentation
├── lambda_function.py      # Main Lambda handler for S3 events (Transcribe & Bedrock)
├── generate_agenda.py      # CLI script for pre-meeting agenda generation
├── upload_meeting.py       # CLI script for post-meeting audio upload
├── notification.json       # S3 Event Notification Configuration
└── trust-policy.json       # IAM role trust policy for the Lambda function
```

---

## Deployed Code / GitHub Repo

The source code for this project is public and available on GitHub:
**[ScribeSync GitHub Repository](https://github.com/Judhunja/scribe-sync)**

---

## How to Deploy & Run

This guide will walk you through setting up ScribeSync on your local machine and deploying the necessary backend components to your AWS account.

### 1. Prerequisites

Before starting, ensure you have the following:
- **Python 3.8 or newer** installed on your machine.
- An **AWS Account** with an active subscription.
- **AWS CLI** installed and configured.

---

### 2. Local Machine Setup

Follow these steps to configure your local development environment:

#### Step 1: Clone the Repository
Navigate to the directory where you want to store the project:
```bash
git clone https://github.com/Judhunja/scribe-sync.git
cd scribe-sync
```

#### Step 2: Create a Python Virtual Environment
It is recommended to isolate project dependencies using a virtual environment:
```bash
# Create the environment
python3 -m venv venv

# Activate the environment (Linux/macOS)
source venv/bin/activate

# Activate the environment (Windows)
.\venv\Scripts\activate
```

#### Step 3: Install Dependencies
Install the required packages using pip:
```bash
pip install --upgrade pip
pip install boto3
```

#### Step 4: Configure AWS Credentials
To allow local scripts (`generate_agenda.py` and `upload_meeting.py`) to interact with AWS services, configure your credentials:
```bash
aws configure
```
You will be prompted to enter:
- **AWS Access Key ID**: Your IAM user access key.
- **AWS Secret Access Key**: Your IAM user secret key.
- **Default region name**: `us-east-1` (or your preferred region where Bedrock is active).
- **Default output format**: `json`

#### Step 5: Configure Application Settings
Open `upload_meeting.py` and locate the `MY_BUCKET` variable:
```python
MY_BUCKET = "your-unique-s3-bucket-name"
```
Replace the placeholder with the name of the S3 bucket you will create in the next section.

---

### 3. AWS Infrastructure Provisioning

ScribeSync relies on AWS serverless services. Follow these steps to set up the infrastructure:

#### Step 1: Create the DynamoDB Table
1. Open the Amazon DynamoDB console.
2. Click **Create table**.
3. Name the table `MeetingDevBot`.
4. Set the **Partition key** to `meetingId` (Type: `String`).
5. Keep other settings at their defaults and click **Create table**.

#### Step 2: Create the S3 Bucket
1. Open the Amazon S3 console.
2. Click **Create bucket** and assign it a globally unique name (e.g., `scribesync-meeting-storage-123`).
3. Under Object Ownership, select **ACLs disabled**.
4. Click **Create bucket**.
5. Once created, open the bucket and create two folders: `audio/` and `transcripts/`.

#### Step 3: Set Up IAM Permissions for Lambda
1. Open the IAM console.
2. Go to **Roles** and click **Create role**.
3. Select **AWS service** as the trusted entity type, and choose **Lambda** from the service dropdown.
4. Click **Next** and proceed without policies for now to create the role name (e.g., `ScribeSyncLambdaRole`).
5. Open the newly created role and attach a custom policy containing permissions for:
   - **Amazon S3**: `GetObject` and `PutObject` on your bucket.
   - **Amazon Transcribe**: `StartTranscriptionJob`.
   - **Amazon Bedrock**: `InvokeModel` on `amazon.nova-micro-v1:0`.
   - **Amazon DynamoDB**: `GetItem` and `UpdateItem` on the `MeetingDevBot` table.
   - **CloudWatch Logs**: Permission to create log groups and write log streams.

You can reference the `trust-policy.json` file in the repository to view the trust relationship document.

#### Step 4: Deploy the AWS Lambda Function
1. Create a deployment package containing `lambda_function.py`. If you do not have external packages, you can paste the code directly into the AWS Lambda console editor:
   - Create a function named `MeetingProcessor`.
   - Choose **Python 3.8** (or newer) as the runtime.
   - Select the `ScribeSyncLambdaRole` as the execution role.
2. Under **Configuration** > **General configuration**, edit the Timeout to **3 minutes**.
3. Deploy the code from `lambda_function.py`.

#### Step 5: Configure S3 Event Notifications
1. Return to the Amazon S3 console, open your bucket, and click the **Properties** tab.
2. Scroll down to **Event notifications** and click **Create event notification**.
3. Create two notification triggers matching the configuration in `notification.json`:
   - **Trigger 1**: Name it `AudioUpload`, set Prefix to `audio/`, select Event Types `s3:ObjectCreated:*`, and select your Lambda function `MeetingProcessor` as the destination.
   - **Trigger 2**: Name it `TranscriptCreated`, set Prefix to `transcripts/`, select Event Types `s3:ObjectCreated:*`, and select your Lambda function `MeetingProcessor` as the destination.

---

### 4. Running ScribeSync

With everything configured, you can now run the application locally:

#### Step 1: Draft the Agenda
Run the agenda generator before the meeting starts:
```bash
python generate_agenda.py
```
- Enter the **Meeting Title** and **Meeting Objectives** when prompted.
- The script will call Bedrock to generate your agenda and talking points, print them to the terminal, and save the metadata to DynamoDB.
- **Copy the unique Meeting ID** printed at the end (e.g., `meeting_a1b2c3`).

#### Step 2: Record the Meeting & Upload Audio
Once the meeting ends and you have the audio recording (MP3, WAV, or M4A):
```bash
python upload_meeting.py
```
- Paste the **Meeting ID** you saved in Step 1.
- Enter the path to your local audio recording file (e.g., `./meeting.m4a`).
- The script uploads the audio to S3, updating the meeting state.
- S3 triggers the transcription job in the background, which subsequently runs the Bedrock analysis once complete. The updated notes, decisions, and action items will populate in your `MeetingDevBot` DynamoDB table under the corresponding `meetingId`.
