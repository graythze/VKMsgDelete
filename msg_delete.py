import requests
import time
import argparse

# Config values. Probably no need to tweak
bulk_message_size = 100
api_timeout = 0.34


def delete_messages(min_msg: int, max_msg: int, vk_token: str):
    for i in range(min_msg, max_msg, bulk_message_size):
        msgs = ",".join(map(str, range(i, min(i + bulk_message_size, max_msg))))
        print(f"Deleting messages: {msgs}")

        response = requests.get(
            "https://api.vk.ru/method/messages.delete",
            params={
                "message_ids": msgs,
                "delete_for_all": 1,
                "v": "5.199",
                "access_token": vk_token
            }
        )

        print(response.json())
        time.sleep(api_timeout)


def call_vk_api(method: str, params: dict, vk_token: str):
    api_params = {
        **params,
        "v": "5.199",
        "access_token": vk_token
    }
    response = requests.get(
        f"https://api.vk.ru/method/{method}",
        params=api_params
    )
    response.raise_for_status()

    result = response.json()
    if "error" in result:
        raise RuntimeError(f"VK API {method} error: {result['error']}")

    time.sleep(api_timeout)
    return result.get("response")


def delete_peer_history(peer_id: int, vk_token: str):
    previous_message_ids = None

    while True:
        history = call_vk_api(
            "messages.getHistory",
            {
                "peer_id": peer_id,
                "count": 200,
                "offset": 0,
                "rev": 0
            },
            vk_token
        )

        if not isinstance(history, dict) or "items" not in history:
            raise RuntimeError(f"VK returned an invalid history response for peer {peer_id}")

        messages = history["items"]
        if not messages:
            print(f"No messages remain in peer {peer_id}")
            return

        message_ids = [message.get("id") for message in messages]
        if any(message_id is None for message_id in message_ids):
            raise RuntimeError(f"VK returned a message without an ID for peer {peer_id}")

        if message_ids == previous_message_ids:
            raise RuntimeError(
                f"No messages were removed from peer {peer_id}; stopping to avoid an endless loop"
            )
        previous_message_ids = message_ids

        for i in range(0, len(message_ids), bulk_message_size):
            batch = message_ids[i:i + bulk_message_size]
            print(f"Deleting {len(batch)} messages from peer {peer_id}")
            result = call_vk_api(
                "messages.delete",
                {
                    "peer_id": peer_id,
                    "message_ids": ",".join(map(str, batch)),
                    "delete_for_all": 1
                },
                vk_token
            )
            print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="VK Message Remover")
    parser.add_argument(
        "--min_msg",
        type=int,
        help="Start message ID for range deletion"
    )
    parser.add_argument(
        "--max_msg",
        type=int,
        help="End message ID for range deletion"
    )
    parser.add_argument("--vk_token", type=str, required=True, help="VK Token")
    parser.add_argument(
        "--peer_ids",
        type=str,
        help="Comma-separated user or conversation peer IDs; deletes each full history"
    )

    args = parser.parse_args()

    if args.peer_ids is not None:
        try:
            peer_ids = [int(value.strip()) for value in args.peer_ids.split(",")]
        except ValueError:
            parser.error("--peer_ids must contain comma-separated integer IDs")

        if not peer_ids:
            parser.error("--peer_ids must contain at least one ID")

        for peer_id in peer_ids:
            delete_peer_history(peer_id, args.vk_token)
    else:
        if args.min_msg is None or args.max_msg is None:
            parser.error("--min_msg and --max_msg are required unless --peer_ids is used")
        delete_messages(args.min_msg, args.max_msg, args.vk_token)
