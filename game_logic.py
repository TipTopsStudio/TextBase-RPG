#!/usr/bin/env python3
"""
Game Logic Module for Multiplayer RPG
Adapted from the original TextBase RPG for multiplayer use
"""

import random
import json
import uuid
import time
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from collections import defaultdict

# Import the original game data and utilities
import sys
import os

# Add the current directory to path to import original game
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Core RPG data from original game
from original_game_data import (
    RACES, CLASSES, RACIAL_BONUSES, CLASS_BONUSES,
    MELEE_WEAPONS, RANGED_WEAPONS, WEAPON_BASE_DICE,
    ARMOR_ITEMS, JEWELRY_ITEMS
)

@dataclass
class Player:
    """Multiplayer player class"""
    id: str
    name: str
    session_id: str
    race: str = ""
    character_class: str = ""
    subclass: str = ""
    level: int = 1
    experience: int = 0
    gold: int = 100
    
    # Stats
    strength: int = 10
    dexterity: int = 10
    constitution: int = 10
    intelligence: int = 10
    wisdom: int = 10
    charisma: int = 10
    
    # Combat stats
    max_hp: int = 20
    current_hp: int = 20
    armor_class: int = 10
    
    # Equipment
    equipped_weapon: Optional[str] = None
    equipped_armor: Optional[str] = None
    equipped_necklace: Optional[str] = None
    equipped_ring: Optional[str] = None
    
    # Inventory - {item_name: {rarity: quantity}}
    inventory: Dict[str, Dict[str, int]] = field(default_factory=dict)
    
    # Game state
    location: str = "Town"
    in_combat: bool = False
    last_action_time: float = field(default_factory=time.time)
    
    # Multiplayer specific
    ready: bool = False
    room_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert player to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'name': self.name,
            'race': self.race,
            'character_class': self.character_class,
            'subclass': self.subclass,
            'level': self.level,
            'experience': self.experience,
            'gold': self.gold,
            'stats': {
                'strength': self.strength,
                'dexterity': self.dexterity,
                'constitution': self.constitution,
                'intelligence': self.intelligence,
                'wisdom': self.wisdom,
                'charisma': self.charisma
            },
            'combat': {
                'max_hp': self.max_hp,
                'current_hp': self.current_hp,
                'armor_class': self.armor_class
            },
            'equipment': {
                'weapon': self.equipped_weapon,
                'armor': self.equipped_armor,
                'necklace': self.equipped_necklace,
                'ring': self.equipped_ring
            },
            'inventory': self.inventory,
            'location': self.location,
            'ready': self.ready,
            'in_combat': self.in_combat
        }
    
    def calculate_total_stats(self):
        """Calculate total stats including equipment bonuses"""
        # Start with base stats + racial + class bonuses
        if self.race in RACIAL_BONUSES:
            racial = RACIAL_BONUSES[self.race]
            base_str = self.strength + racial.get('str', 0)
            base_dex = self.dexterity + racial.get('dex', 0)
            base_con = self.constitution + racial.get('con', 0)
            base_int = self.intelligence + racial.get('int', 0)
            base_wis = self.wisdom + racial.get('wis', 0)
            base_cha = self.charisma + racial.get('cha', 0)
        else:
            base_str = self.strength
            base_dex = self.dexterity
            base_con = self.constitution
            base_int = self.intelligence
            base_wis = self.wisdom
            base_cha = self.charisma
        
        if self.character_class in CLASS_BONUSES:
            class_bonus = CLASS_BONUSES[self.character_class]
            base_str += class_bonus.get('str', 0)
            base_dex += class_bonus.get('dex', 0)
            base_con += class_bonus.get('con', 0)
            base_int += class_bonus.get('int', 0)
            base_wis += class_bonus.get('wis', 0)
            base_cha += class_bonus.get('cha', 0)
        
        # TODO: Add equipment bonuses
        # This would need to be implemented based on equipped items
        
        return {
            'strength': max(1, base_str),
            'dexterity': max(1, base_dex),
            'constitution': max(1, base_con),
            'intelligence': max(1, base_int),
            'wisdom': max(1, base_wis),
            'charisma': max(1, base_cha)
        }

class GameRoom:
    """Manages a multiplayer game room"""
    
    def __init__(self, room_id: str, name: str, max_players: int = 4):
        self.id = room_id
        self.name = name
        self.max_players = max_players
        self.players: Dict[str, Player] = {}
        self.game_state = "waiting"  # waiting, character_creation, playing, combat
        self.day = 1
        self.created_at = datetime.now()
        self.last_update = time.time()
        
        # Game world state
        self.market_items = {}
        self.blacksmith_items = {}
        self.active_quests = []
        
        # Combat state
        self.combat_participants = []
        self.combat_turn_order = []
        self.current_turn = 0
        self.enemies = []
    
    def add_player(self, player: Player):
        """Add a player to the room"""
        if len(self.players) < self.max_players:
            self.players[player.id] = player
            player.room_id = self.id
            return True
        return False
    
    def remove_player(self, player_id: str):
        """Remove a player from the room"""
        if player_id in self.players:
            del self.players[player_id]
    
    def get_player(self, player_id: str) -> Optional[Player]:
        """Get a player by ID"""
        return self.players.get(player_id)
    
    def process_action(self, player_id: str, action_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process a game action from a player"""
        player = self.get_player(player_id)
        if not player:
            return {'error': 'Player not found'}
        
        action_type = action_data.get('type')
        
        if action_type == 'create_character':
            return self.handle_character_creation(player, action_data)
        elif action_type == 'move':
            return self.handle_movement(player, action_data)
        elif action_type == 'combat_action':
            return self.handle_combat_action(player, action_data)
        elif action_type == 'shop_action':
            return self.handle_shop_action(player, action_data)
        elif action_type == 'inventory_action':
            return self.handle_inventory_action(player, action_data)
        elif action_type == 'ready_toggle':
            return self.handle_ready_toggle(player)
        else:
            return {'error': f'Unknown action type: {action_type}'}
    
    def handle_character_creation(self, player: Player, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle character creation"""
        race = data.get('race')
        character_class = data.get('class')
        subclass = data.get('subclass')
        
        if race not in RACES:
            return {'error': 'Invalid race'}
        
        if character_class not in CLASSES:
            return {'error': 'Invalid class'}
        
        if subclass not in CLASSES[character_class]:
            return {'error': 'Invalid subclass'}
        
        # Set character details
        player.race = race
        player.character_class = character_class
        player.subclass = subclass
        
        # Apply racial and class bonuses
        self.apply_character_bonuses(player)
        
        return {
            'success': True,
            'message': f'Character created: {race} {character_class} ({subclass})',
            'player_data': player.to_dict(),
            'broadcast': True
        }
    
    def apply_character_bonuses(self, player: Player):
        """Apply racial and class stat bonuses"""
        if player.race in RACIAL_BONUSES:
            racial = RACIAL_BONUSES[player.race]
            player.strength += racial.get('str', 0)
            player.dexterity += racial.get('dex', 0)
            player.constitution += racial.get('con', 0)
            player.intelligence += racial.get('int', 0)
            player.wisdom += racial.get('wis', 0)
            player.charisma += racial.get('cha', 0)
        
        if player.character_class in CLASS_BONUSES:
            class_bonus = CLASS_BONUSES[player.character_class]
            player.strength += class_bonus.get('str', 0)
            player.dexterity += class_bonus.get('dex', 0)
            player.constitution += class_bonus.get('con', 0)
            player.intelligence += class_bonus.get('int', 0)
            player.wisdom += class_bonus.get('wis', 0)
            player.charisma += class_bonus.get('cha', 0)
        
        # Calculate HP based on constitution
        con_bonus = max(-5, (player.constitution - 10) // 2)
        player.max_hp = max(1, 20 + con_bonus)
        player.current_hp = player.max_hp
    
    def handle_movement(self, player: Player, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle player movement"""
        destination = data.get('destination')
        valid_locations = ['Town', 'Market', 'Blacksmith', 'Tavern', 'Forest', 'Dungeon']
        
        if destination not in valid_locations:
            return {'error': 'Invalid destination'}
        
        if player.in_combat:
            return {'error': 'Cannot move during combat'}
        
        old_location = player.location
        player.location = destination
        
        return {
            'success': True,
            'message': f'Moved from {old_location} to {destination}',
            'player_data': player.to_dict(),
            'broadcast': True
        }
    
    def handle_ready_toggle(self, player: Player) -> Dict[str, Any]:
        """Toggle player ready status"""
        player.ready = not player.ready
        
        # Check if all players are ready
        all_ready = len(self.players) > 0 and all(p.ready for p in self.players.values())
        
        result = {
            'success': True,
            'message': f'Player {player.name} is {"ready" if player.ready else "not ready"}',
            'player_data': player.to_dict(),
            'broadcast': True
        }
        
        if all_ready and self.game_state == "waiting":
            self.game_state = "playing"
            result['game_started'] = True
            result['message'] += ' - Game started!'
        
        return result
    
    def handle_combat_action(self, player: Player, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle combat actions"""
        # Placeholder for combat system
        action = data.get('action')
        
        if not player.in_combat:
            return {'error': 'Not in combat'}
        
        # Simple combat implementation
        if action == 'attack':
            damage = random.randint(1, 6)
            return {
                'success': True,
                'message': f'{player.name} attacks for {damage} damage!',
                'damage': damage,
                'broadcast': True
            }
        
        return {'error': 'Invalid combat action'}
    
    def handle_shop_action(self, player: Player, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle shop interactions"""
        # Placeholder for shop system
        return {'success': True, 'message': 'Shop system not yet implemented'}
    
    def handle_inventory_action(self, player: Player, data: Dict[str, Any]) -> Dict[str, Any]:
        """Handle inventory actions"""
        # Placeholder for inventory system
        return {'success': True, 'message': 'Inventory system not yet implemented'}
    
    def needs_update(self) -> bool:
        """Check if the room needs periodic updates"""
        return time.time() - self.last_update > 30  # Update every 30 seconds
    
    def get_periodic_updates(self) -> Dict[str, Any]:
        """Get periodic game updates"""
        self.last_update = time.time()
        
        # Generate daily events, market updates, etc.
        updates = {
            'type': 'periodic_update',
            'day': self.day,
            'timestamp': datetime.now().isoformat()
        }
        
        return updates
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert room to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'name': self.name,
            'max_players': self.max_players,
            'game_state': self.game_state,
            'day': self.day,
            'players': [player.to_dict() for player in self.players.values()],
            'created_at': self.created_at.isoformat()
        }

def create_new_player(name: str, session_id: str) -> Player:
    """Create a new player instance"""
    player_id = str(uuid.uuid4())[:8]
    return Player(
        id=player_id,
        name=name,
        session_id=session_id
    )

def roll_dice(sides: int) -> int:
    """Roll a dice with given number of sides"""
    return random.randint(1, sides)

def generate_random_item(rarity: str = "Common") -> Tuple[str, str]:
    """Generate a random item of given rarity"""
    if rarity == "Common":
        items = ARMOR_ITEMS["Common"]
    elif rarity == "Uncommon":
        items = ARMOR_ITEMS["Uncommon"]
    elif rarity == "Rare":
        items = ARMOR_ITEMS["Rare"]
    elif rarity == "Epic":
        items = ARMOR_ITEMS["Epic"]
    elif rarity == "Legendary":
        items = ARMOR_ITEMS["Legendary"]
    else:
        items = ARMOR_ITEMS["Common"]
    
    if items:
        item = random.choice(items)
        return item["name"], rarity
    
    return "Simple Cloth", "Common"