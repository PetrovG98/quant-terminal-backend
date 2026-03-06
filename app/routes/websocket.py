"""
WebSocket endpoint for real-time terminal updates.
Pushes snapshots to connected frontend clients at configured intervals.
"""

import asyncio
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import TRACKED_ASSETS, PRICE_REFRESH, TA_REFRESH
from app.services.market_data import fetch_asset_price
from app.services.technical_analysis import compute_indicators, generate_signal
from app.services.market_data import fetch_historical_df

logger = logging.getLogger(__name__)
router = APIRouter()

# Connected clients registry
connected_clients: set[WebSocket] = set()


@router.websocket("/ws/terminal")
async def terminal_websocket(websocket: WebSocket):
    """
    WebSocket endpoint that streams real-time market data.
    Client connects -> receives periodic snapshots for all tracked assets.
    """
    await websocket.accept()
    connected_clients.add(websocket)
    logger.info(f"WebSocket client connected. Total: {len(connected_clients)}")

    try:
        # Send initial snapshot immediately
        await _send_price_update(websocket)

        # Then loop: listen for client messages + send periodic updates
        while True:
            try:
                # Wait for client message or timeout (for periodic push)
                data = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=PRICE_REFRESH,
                )
                # Handle client requests
                await _handle_client_message(websocket, data)
            except asyncio.TimeoutError:
                # No client message - send periodic update
                await _send_price_update(websocket)

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected.")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        connected_clients.discard(websocket)
        logger.info(f"Client removed. Remaining: {len(connected_clients)}")


async def _send_price_update(websocket: WebSocket):
    """Send current prices for all tracked assets."""
    payload = {
        "type": "price_update",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": {},
    }

    for symbol in TRACKED_ASSETS:
        try:
            price = fetch_asset_price(symbol)
            payload["data"][symbol] = price.model_dump()
        except Exception as e:
            payload["data"][symbol] = {
                "error": str(e),
                "symbol": symbol,
            }

    await websocket.send_text(json.dumps(payload))


async def _handle_client_message(websocket: WebSocket, data: str):
    """
    Handle incoming client requests.
    Supported messages:
      {"action": "subscribe", "symbols": ["BTC", "GOLD"]}
      {"action": "snapshot", "symbol": "BTC"}
      {"action": "technical", "symbol": "SP500"}
    """
    try:
        msg = json.loads(data)
    except json.JSONDecodeError:
        await websocket.send_text(json.dumps({"error": "Invalid JSON"}))
        return

    action = msg.get("action", "")

    if action == "snapshot":
        symbol = msg.get("symbol", "").upper()
        if symbol not in TRACKED_ASSETS:
            await websocket.send_text(json.dumps({
                "error": f"Unknown asset: {symbol}",
                "tracked": list(TRACKED_ASSETS.keys()),
            }))
            return

        snapshot = {"type": "snapshot", "symbol": symbol, "data": {}}
        try:
            price = fetch_asset_price(symbol)
            snapshot["data"]["price"] = price.model_dump()
        except Exception as e:
            snapshot["data"]["price"] = {"error": str(e)}

        try:
            df = fetch_historical_df(symbol)
            indicators = compute_indicators(df)
            current_price = float(df["Close"].iloc[-1])
            signal = generate_signal(symbol, indicators, current_price)
            snapshot["data"]["technical"] = signal.model_dump()
        except Exception as e:
            snapshot["data"]["technical"] = {"error": str(e)}

        snapshot["timestamp"] = datetime.now(timezone.utc).isoformat()
        await websocket.send_text(json.dumps(snapshot))

    elif action == "technical":
        symbol = msg.get("symbol", "").upper()
        try:
            df = fetch_historical_df(symbol)
            indicators = compute_indicators(df)
            current_price = float(df["Close"].iloc[-1])
            signal = generate_signal(symbol, indicators, current_price)
            await websocket.send_text(json.dumps({
                "type": "technical",
                "symbol": symbol,
                "data": signal.model_dump(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }))
        except Exception as e:
            await websocket.send_text(json.dumps({"error": str(e)}))

    elif action == "ping":
        await websocket.send_text(json.dumps({"type": "pong"}))

    else:
        await websocket.send_text(json.dumps({
            "error": f"Unknown action: {action}",
            "supported": ["snapshot", "technical", "ping"],
        }))


async def broadcast_to_all(message: dict):
    """Broadcast a message to all connected WebSocket clients."""
    if not connected_clients:
        return

    payload = json.dumps(message)
    disconnected = set()

    for client in connected_clients:
        try:
            await client.send_text(payload)
        except Exception:
            disconnected.add(client)

    connected_clients.difference_update(disconnected)
