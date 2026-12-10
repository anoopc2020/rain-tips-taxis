"""Ask the Bedrock structured knowledge base a question in plain English.

  python kb_ask.py "How many trips were there in January?"           # SQL only
  python kb_ask.py --answer "How many trips were there in January?"  # run it and answer

Set KB_ID to your knowledge base ID (Bedrock console -> Knowledge Bases), and AWS_PROFILE /
AWS_REGION as usual. SQL generation costs $0.002 per question; --answer also runs the SQL in
Redshift and has a model write the answer.
"""
import os
import sys

import boto3

KB_ID = os.environ["KB_ID"]
MODEL_ID = os.environ.get("MODEL_ID", "amazon.nova-lite-v1:0")   # small and cheap is enough

session = boto3.Session()
region = session.region_name or "us-east-1"
account = session.client("sts").get_caller_identity()["Account"]
rt = session.client("bedrock-agent-runtime", region_name=region)

args = sys.argv[1:]
answer = "--answer" in args
question = " ".join(a for a in args if a != "--answer")

if not answer:
    # generate_query: the SQL only. Good for checking the query before trusting an answer.
    sql = rt.generate_query(
        queryGenerationInput={"type": "TEXT", "text": question},
        transformationConfiguration={
            "mode": "TEXT_TO_SQL",
            "textToSqlConfiguration": {
                "type": "KNOWLEDGE_BASE",
                "knowledgeBaseConfiguration": {
                    "knowledgeBaseArn": f"arn:aws:bedrock:{region}:{account}:knowledge-base/{KB_ID}"},
            },
        },
    )["queries"][0]["sql"]
    print(sql)
else:
    # retrieve_and_generate: writes the SQL, runs it on Redshift, and has the model answer.
    r = rt.retrieve_and_generate(
        input={"text": question},
        retrieveAndGenerateConfiguration={
            "type": "KNOWLEDGE_BASE",
            "knowledgeBaseConfiguration": {
                "knowledgeBaseId": KB_ID,
                "modelArn": f"arn:aws:bedrock:{region}::foundation-model/{MODEL_ID}",
            },
        },
    )
    print(r["output"]["text"])
    sqls = {ref.get("location", {}).get("sqlLocation", {}).get("query")
            for c in r.get("citations", []) for ref in c.get("retrievedReferences", [])}
    for sql in filter(None, sqls):
        print("\nSQL:", sql)
