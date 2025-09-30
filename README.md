# Multiplayer Text-Based RPG

A multiplayer web-based version of the original Text-Based RPG, ready for deployment on Railway.

## Features

- **Multiplayer Support**: Up to 4 players per game room
- **Real-time Communication**: WebSocket-based real-time gameplay and chat
- **Character Creation**: Choose from multiple races and classes
- **Web Interface**: Modern web-based UI accessible from any browser
- **Room System**: Create or join game rooms
- **Railway Ready**: Configured for easy deployment on Railway

## Quick Start (Local Development)

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Server**:
   ```bash
   python app.py
   ```

3. **Access the Game**:
   Open your browser to `http://localhost:5000`

## Railway Deployment

### Method 1: Deploy from GitHub

1. **Push to GitHub**:
   ```bash
   git init
   git add .
   git commit -m "Initial commit"
   git remote add origin <your-github-repo-url>
   git push -u origin main
   ```

2. **Deploy on Railway**:
   - Go to [Railway.app](https://railway.app)
   - Click "Deploy from GitHub repo"
   - Select your repository
   - Railway will automatically detect and deploy your Flask app

### Method 2: Deploy with Railway CLI

1. **Install Railway CLI**:
   ```bash
   npm install -g @railway/cli
   ```

2. **Login and Deploy**:
   ```bash
   railway login
   railway init
   railway up
   ```

### Environment Variables (Optional)

Set these environment variables in Railway dashboard if needed:
- `SECRET_KEY`: Flask secret key (auto-generated if not set)
- `PORT`: Port number (automatically set by Railway)

## Game Structure

### Files Overview

- **`app.py`**: Main Flask/SocketIO server
- **`game_logic.py`**: Multiplayer game logic and room management
- **`original_game_data.py`**: Game data (races, classes, items, etc.)
- **`templates/index.html`**: Web client interface
- **`requirements.txt`**: Python dependencies
- **`Procfile`**: Railway deployment configuration
- **`railway.json`**: Railway-specific settings

### Architecture

```
Client (Browser) <--> Flask-SocketIO Server <--> Game Logic
     ^                       ^                      ^
     |                       |                      |
   Web UI              WebSocket Events      Room Management
```

## How to Play

1. **Join a Room**: Enter your name and create/join a game room
2. **Create Character**: Select race, class, and subclass
3. **Explore**: Use location buttons to move around the game world
4. **Chat**: Use the chat system to communicate with other players
5. **Commands**: Type `/help` for available commands

## Multiplayer Features

- **Room Management**: Create private rooms or join existing ones
- **Real-time Updates**: All players see actions immediately
- **Character Persistence**: Characters saved during game session
- **Chat System**: Built-in chat for player communication
- **Ready System**: Players ready up before game starts

## Technical Details

### WebSocket Events

- `create_room`: Create a new game room
- `join_room`: Join an existing room
- `game_action`: Send game actions (move, combat, etc.)
- `chat_message`: Send chat messages
- `list_rooms`: Get available rooms

### Game Actions

- `create_character`: Character creation
- `move`: Movement between locations
- `ready_toggle`: Toggle ready status
- `combat_action`: Combat actions
- `shop_action`: Shop interactions
- `inventory_action`: Inventory management

## Scaling Considerations

- **Horizontal Scaling**: Each Railway instance can handle multiple rooms
- **Room Cleanup**: Empty rooms are automatically cleaned up
- **Memory Management**: Game state is kept in memory (consider Redis for persistence)
- **Connection Handling**: Uses eventlet for efficient WebSocket connections

## Development Notes

The multiplayer version maintains compatibility with the original game's core mechanics while adding:

- WebSocket-based real-time communication
- Room-based multiplayer sessions
- Web-based user interface
- Cloud deployment readiness

## Troubleshooting

### Common Issues

1. **Port Issues**: Railway automatically sets PORT environment variable
2. **WebSocket Connections**: Ensure CORS is properly configured
3. **Memory Usage**: Monitor room count and player sessions
4. **Dependencies**: Make sure all requirements are in requirements.txt

### Logs

Check Railway logs for debugging:
```bash
railway logs
```

### Health Check

The server includes a health check endpoint at `/health` for monitoring.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test locally
5. Submit a pull request

## License

Based on the original Text-Based RPG game code.