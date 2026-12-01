import os
import pika
import json


def publish_document(document_id, version, region):
    credentials = pika.PlainCredentials(
        os.environ["RABBITMQ_USER"],
        os.environ["RABBITMQ_PASSWORD"]
    )

    connection = pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.getenv("RABBITMQ_HOST", "localhost"),
            credentials=credentials
        )
    )

    try:
        channel = connection.channel()

        channel.queue_declare(
            queue="document_processing",
            durable=True,
            arguments={"x-dead-letter-exchange": "document_processing.dlx"},
        )

        channel.confirm_delivery()

        channel.basic_publish(
            exchange="",
            routing_key="document_processing",
            body=json.dumps({
                "document_id": str(document_id),
                "version": version,
                "region": region,
            }),
            properties=pika.BasicProperties(
                delivery_mode=2
            ),
            mandatory=True
        )
    finally:
        connection.close()