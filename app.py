#!/usr/bin/env python3
"""
Multiplayer Text-Based RPG Server
A Flask/SocketIO server for multiplayer RPG gameplay
Ready for Railway deployment
"""

from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room, leave_room
import json
import uuid
import threading
import time
from datetime import datetime
import os
import logging
from collections import defaultdict

# Import our game logic
from game_logic import GameState, Player, GameRoom, create_new_player

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-here')

# Initialize SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", logger=True, engineio_logger=True)

# Global game state
game_rooms = {}  # room_id -> GameRoom
player_sessions = {}  # session_id -> player_id
room_sessions = {}  # session_id -> room_id

@app.route('/')
def index():
    """Serve the main game client"""
    return render_template('index.html')

@app.route('/health')
def health_check():
    """Health check endpoint for Railway"""
    return {'status': 'healthy', 'timestamp': datetime.now().isoformat()}

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    session_id = request.sid
    logger.info(f"Client connected: {session_id}")
    
    emit('connected', {'session_id': session_id})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    session_id = request.sid
    logger.info(f"Client disconnected: {session_id}")
    
    # Clean up player session
    if session_id in player_sessions:
        player_id = player_sessions[session_id]
        room_id = room_sessions.get(session_id)
        
        if room_id and room_id in game_rooms:
            game_room = game_rooms[room_id]
            game_room.remove_player(player_id)
            
            # Notify other players in the room
            socketio.emit('player_left', {
                'player_id': player_id,
                'message': f"Player {player_id} has left the game."
            }, room=room_id)
            
            # Clean up empty rooms
            if len(game_room.players) == 0:
                del game_rooms[room_id]
        
        del player_sessions[session_id]
        if session_id in room_sessions:
            del room_sessions[session_id]

@socketio.on('create_room')
def handle_create_room(data):
    """Create a new game room"""
    session_id = request.sid
    room_name = data.get('room_name', f'Room_{len(game_rooms) + 1}')
    max_players = data.get('max_players', 4)
    
    room_id = str(uuid.uuid4())[:8]
    game_room = GameRoom(room_id, room_name, max_players)
    game_rooms[room_id] = game_room
    
    logger.info(f"Room created: {room_id} by {session_id}")
    
    emit('room_created', {
        'room_id': room_id,
        'room_name': room_name,
        'max_players': max_players
    })

@socketio.on('join_room')
def handle_join_room(data):
    """Join an existing game room"""
    session_id = request.sid
    room_id = data.get('room_id')
    player_name = data.get('player_name', f'Player_{session_id[:6]}')
    
    if room_id not in game_rooms:
        emit('error', {'message': 'Room not found'})
        return
    
    game_room = game_rooms[room_id]
    
    if len(game_room.players) >= game_room.max_players:
        emit('error', {'message': 'Room is full'})
        return
    
    # Create new player
    player = create_new_player(player_name, session_id)
    game_room.add_player(player)
    
    # Store session mappings
    player_sessions[session_id] = player.id
    room_sessions[session_id] = room_id
    
    # Join the SocketIO room
    join_room(room_id)
    
    logger.info(f"Player {player_name} joined room {room_id}")
    
    # Notify the player
    emit('joined_room', {
        'room_id': room_id,
        'player_id': player.id,
        'room_info': game_room.to_dict()
    })
    
    # Notify other players in the room
    socketio.emit('player_joined', {
        'player_id': player.id,
        'player_name': player_name,
        'message': f"{player_name} has joined the game!"
    }, room=room_id, include_self=False)

@socketio.on('list_rooms')
def handle_list_rooms():
    """List available game rooms"""
    rooms_list = []
    for room_id, game_room in game_rooms.items():
        rooms_list.append({
            'room_id': room_id,
            'room_name': game_room.name,
            'players': len(game_room.players),
            'max_players': game_room.max_players,
            'status': 'waiting' if len(game_room.players) < game_room.max_players else 'full'
        })
    
    emit('rooms_list', {'rooms': rooms_list})

@socketio.on('game_action')
def handle_game_action(data):
    """Handle game actions from players"""
    session_id = request.sid
    
    if session_id not in player_sessions:
        emit('error', {'message': 'Not in a game'})
        return
    
    player_id = player_sessions[session_id]
    room_id = room_sessions[session_id]
    
    if room_id not in game_rooms:
        emit('error', {'message': 'Room not found'})
        return
    
    game_room = game_rooms[room_id]
    
    try:
        # Process the game action
        result = game_room.process_action(player_id, data)
        
        # Send result to the player
        emit('game_response', result)
        
        # If the action affects other players, broadcast it
        if result.get('broadcast'):
            socketio.emit('game_update', result, room=room_id, include_self=False)
        
        # Update all players with current game state
        socketio.emit('game_state_update', {
            'room_state': game_room.to_dict()
        }, room=room_id)
        
    except Exception as e:
        logger.error(f"Error processing action: {e}")
        emit('error', {'message': 'Failed to process action'})

@socketio.on('chat_message')
def handle_chat_message(data):
    """Handle chat messages between players"""
    session_id = request.sid
    
    if session_id not in player_sessions:
        emit('error', {'message': 'Not in a game'})
        return
    
    player_id = player_sessions[session_id]
    room_id = room_sessions[session_id]
    message = data.get('message', '')
    
    if room_id and len(message.strip()) > 0:
        game_room = game_rooms[room_id]
        player = game_room.get_player(player_id)
        
        chat_data = {
            'player_id': player_id,
            'player_name': player.name if player else 'Unknown',
            'message': message,
            'timestamp': datetime.now().isoformat()
        }
        
        # Broadcast to all players in the room
        socketio.emit('chat_message', chat_data, room=room_id)

@socketio.on('get_game_state')
def handle_get_game_state():
    """Get current game state for a player"""
    session_id = request.sid
    
    if session_id not in player_sessions:
        emit('error', {'message': 'Not in a game'})
        return
    
    room_id = room_sessions[session_id]
    
    if room_id in game_rooms:
        game_room = game_rooms[room_id]
        emit('game_state', {
            'room_state': game_room.to_dict()
        })

# Periodic game state updates
def background_updates():
    """Background thread for periodic game updates"""
    while True:
        try:
            # Process any time-based game events
            for room_id, game_room in list(game_rooms.items()):
                if game_room.needs_update():
                    updates = game_room.get_periodic_updates()
                    if updates:
                        socketio.emit('periodic_update', updates, room=room_id)
            
            time.sleep(5)  # Update every 5 seconds
        except Exception as e:
            logger.error(f"Background update error: {e}")
            time.sleep(10)

# Start background thread
if __name__ == '__main__':
    # Start the background update thread
    update_thread = threading.Thread(target=background_updates, daemon=True)
    update_thread.start()
    
    # Get port from environment variable (Railway sets this)
    port = int(os.environ.get('PORT', 5000))
    
    # Run the server
    socketio.run(app, host='0.0.0.0', port=port, debug=False)