import asyncio
import websockets

async def test():
    try:
        async with websockets.connect('ws://127.0.0.1:8765') as ws:
            print('CONNECTED!')
            message = await ws.recv()
            print(f'Received: {message}')
            message2 = await ws.recv()
            print(f'Received 2: {message2}')
    except Exception as e:
        print(f"Error: {e}")

asyncio.run(test())
