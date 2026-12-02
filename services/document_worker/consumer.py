import pika
import json
from main import process_document
from database import update_document_status
import time
import psycopg
import os

DEAD_LETTER_EXCHANGE = "document_processing.dlx"
DEAD_LETTER_QUEUE = "document_processing.failed"


def declare_topology(channel):
    channel.exchange_declare(
        exchange=DEAD_LETTER_EXCHANGE,
        exchange_type="fanout",
        durable=True,
    )
    channel.queue_declare(queue=DEAD_LETTER_QUEUE, durable=True)
    channel.queue_bind(queue=DEAD_LETTER_QUEUE, exchange=DEAD_LETTER_EXCHANGE)
    channel.queue_declare(
        queue="document_processing",
        durable=True,
        arguments={"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE},
    )


def callback(channel, method, properties, body):
    document_id = None
    max_attempts = 3

    try:
        message = json.loads(body)
        document_id = message["document_id"]
        update_document_status(document_id, "processing")

        for attempt in range(1, max_attempts + 1):
            try:
                print(f"Processing attempt {attempt}/{max_attempts}")

                process_document(document_id)
                break

            except psycopg.OperationalError as exc:
                print(f"Database error: {exc}")

                if attempt == max_attempts:
                    raise

                time.sleep(2)

    except Exception as exc:
        print(f"Processing failed: {exc}")

        if document_id is not None:
            try:
                update_document_status(document_id, "failed")
            except Exception as db_error:
                print(f"Status update failed: {db_error}")

        channel.basic_nack(
            delivery_tag=method.delivery_tag,
            requeue=False
        )
        return

    channel.basic_ack(
        delivery_tag=method.delivery_tag
    )

    print("Processing completed")


def start_consumer():
    while True:
        try:
            credentials = pika.PlainCredentials(
                os.environ["RABBITMQ_USER"],
                os.environ["RABBITMQ_PASSWORD"],
            )

            connection = pika.BlockingConnection(
                pika.ConnectionParameters(
                    host=os.getenv("RABBITMQ_HOST", "localhost"),
                    credentials=credentials,
                    heartbeat=600,
                )
            )

            channel = connection.channel()
            declare_topology(channel)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(
                queue="document_processing",
                on_message_callback=callback,
                auto_ack=False,
            )

            print("Waiting for documents...", flush=True)
            channel.start_consuming()

        except pika.exceptions.AMQPConnectionError:
            print("RabbitMQ not reachable, retrying in 5 s", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    start_consumer()