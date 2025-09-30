import random
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Text-Based RPG (Console) — Multiple Choice (1–5)
Author: ChatGPT (GPT-5 Thinking)
Run: python rpg_game.py

What’s new in this build:
- Market and Blacksmith stock are now COMPLETELY RANDOMIZED (no more fixed pools, excluding Mythic items).
- Questboard recipes are RANDOMIZED each in-game day from expanded pools.
- Hooded stranger event removed.
- Economy rebalanced (buy/sell values adjusted).

Core rules:
- Multiple-choice inputs (1–5). Global commands at many prompts: {Stats}, !background, [rule], and other hidden commands.
- 1–2 players; shared or separate inventory. Optional AI-controlled NPC party member.
- Town day-loop: Market, Blacksmith, Questboard, Fishing, Gathering, Hunting, Tavern (>=Lv3), Dungeons (>=Lv5).
- Rest allowed only after completing ≥1 quest that day.
- Dice mode: player input their own rolls OR the game rolls for you.
- Inventory sorted: Common → Uncommon → Rare → Epic → Legendary → Mythic.
- Loot rarity (d20): 1–12 Common, 13–19 Rare, 20 Legendary.
"""

import random
import sys
import json
import textwrap
import re
import builtins
import time

# GUI imports - only import if tkinter is available
try:
    import tkinter as tk
    from tkinter import ttk, scrolledtext, messagebox
    GUI_AVAILABLE = True
except ImportError:
    GUI_AVAILABLE = False

# Save the original print so we can restore it if modified
_orig_print = builtins.print

# Helper to print a full message block. No separators are added.
def print_block(lines, file=None):
    """Print a block of lines. `lines` may be a single string or an iterable."""
    if isinstance(lines, str):
        builtins.print(lines, file=file)
    else:
        for ln in lines:
            builtins.print(ln, file=file)

# Ensure builtins.print is the original print (no global boxing)
builtins.print = _orig_print
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

# Global GUI instance
gui_instance = None

# ------------- Utilities -------------

def wrap(s: str, width: int = 90) -> str:
    return "\n".join(textwrap.wrap(s, width=width))

# ANSI colors (may not display in all terminals)
COLOR_RESET = "\033[0m"
COLOR_COMMON = "\033[37m"     # white
COLOR_UNCOMMON = "\033[92m"   # bright green
COLOR_RARE = "\033[94m"       # bright blue
COLOR_EPIC = "\033[95m"       # bright magenta/purple
COLOR_LEGEND = "\033[93m"     # yellow/gold
COLOR_MYTHIC = "\033[91m"     # bright red

# Combat colors
COLOR_PARTY_ATTACK = "\033[32m"   # dark green
COLOR_ENEMY_ATTACK = "\033[31m"   # dark red

# Global toggle for colorized output. Can be turned off for phones/terminals
COLOR_ENABLED = True

def is_gui_mode():
    """Check if GUI mode is currently active"""
    global gui_instance
    return gui_instance is not None

def update_gui_stats(game_state=None):
    """Update the GUI character stats display if GUI is active"""
    global gui_instance
    if gui_instance:
        if game_state:
            gui_instance.game_state = game_state
        gui_instance.force_immediate_update(game_state)

def colorize_item(name: str, rarity: str) -> str:
    if not COLOR_ENABLED:
        return name
    # For GUI mode, still include ANSI codes as they will be parsed by gui_print
    if rarity == 'Uncommon':
        return f"{COLOR_UNCOMMON}{name}{COLOR_RESET}"
    if rarity == 'Rare':
        return f"{COLOR_RARE}{name}{COLOR_RESET}"
    if rarity == 'Epic':
        return f"{COLOR_EPIC}{name}{COLOR_RESET}"
    if rarity == 'Legendary':
        return f"{COLOR_LEGEND}{name}{COLOR_RESET}"
    if rarity == 'Mythic':
        return f"{COLOR_MYTHIC}{name}{COLOR_RESET}"
    return f"{COLOR_COMMON}{name}{COLOR_RESET}"

def print_combat_message(message: str, is_party: bool = True, add_pause: bool = False):
    """Print a combat message in the appropriate color with optional pause."""
    if not COLOR_ENABLED:
        print(message)
    else:
        color = COLOR_PARTY_ATTACK if is_party else COLOR_ENEMY_ATTACK
        print(f"{color}{message}{COLOR_RESET}")
    
    if add_pause:
        time.sleep(2)

def format_item(name: str, rarity: str) -> str:
    """Return a string with a colored rarity tag in front and the colored item name.
    Example: [Rare] Glimmer Koi (where '[Rare]' is colored blue and the name is colored blue).
    """
    tag = name
    if not COLOR_ENABLED:
        rtag = f"[{rarity}]"
        return f"{rtag} {name}"
    # colored rarity tag
    if rarity == 'Uncommon':
        rtag = f"{COLOR_UNCOMMON}[Uncommon]{COLOR_RESET}"
    elif rarity == 'Rare':
        rtag = f"{COLOR_RARE}[Rare]{COLOR_RESET}"
    elif rarity == 'Epic':
        rtag = f"{COLOR_EPIC}[Epic]{COLOR_RESET}"
    elif rarity == 'Legendary':
        rtag = f"{COLOR_LEGEND}[Legendary]{COLOR_RESET}"
    elif rarity == 'Mythic':
        rtag = f"{COLOR_MYTHIC}[Mythic]{COLOR_RESET}"
    else:
        rtag = f"{COLOR_COMMON}[Common]{COLOR_RESET}"
    # colored name
    cname = colorize_item(name, rarity)
    return f"{rtag} {cname}"

def ask(prompt: str) -> str:
    try:
        return input(prompt)
    except EOFError:
        print("\nExiting.")
        sys.exit(0)

def choice_1to5(prompt: str, allow_admin: bool = True) -> str:
    """
    Enforce 1..5 choices. Also allow special commands: {Stats}, !background, [rule].
    """
    while True:
        s = ask(prompt).strip()
        if not s:
            continue
        if allow_admin and (s == "{Stats}" or s == "!background" or (s.startswith("[") and s.endswith("]"))):
            return s
        if s in {"1", "2", "3", "4", "5"}:
            return s
        print("Please enter 1,2,3,4, or 5 (or {Stats}, !background, or [rule]).")

def roll_dice(sides: int) -> int:
    return random.randint(1, sides)

def clamp(n, lo, hi):
    return max(lo, min(hi, n))

def sorted_items(inv: Dict[str, Dict[str, int]]) -> List[Tuple[str, str, int]]:
    order = {"Common": 0, "Uncommon": 1, "Rare": 2, "Epic": 3, "Legendary": 4, "Mythic": 5}
    out = []
    for name, data in sorted(inv.items(), key=lambda x: (order.get(x[1]["rarity"], 99), x[0].lower())):
        out.append((data["rarity"], name, data["qty"]))
    out.sort(key=lambda x: (order.get(x[0], 99), x[1].lower()))
    return out

def ensure_item(inv: Dict[str, Dict[str, int]], name: str, rarity: str, qty: int = 1):
    if name not in inv:
        inv[name] = {"rarity": rarity, "qty": 0}
    inv[name]["qty"] += qty
    if inv[name]["qty"] <= 0:
        del inv[name]
    # Update GUI stats if available
    update_gui_stats()

def save_game(gs: 'GameState', path: str = 'rpg_save.json'):
    try:
        # Minimal save: players' names, inventories and stats
        data = {
            'day': gs.day,
            'players': []
        }
        for p in gs.players:
            data['players'].append({
                'name': p.name,
                'race': p.race,
                'cls': p.cls,
                'level': p.level,
                'xp': p.xp,
                'hp': p.hp,
                'max_hp': p.max_hp,
                'inventory': p.inventory,
                'gear': {k: (v.name if v else None) for k,v in p.gear.items()},
                'talents': p.talents,
                'is_npc': p.is_npc,
                # New ability scores
                'strength': p.strength,
                'dexterity': p.dexterity,
                'constitution': p.constitution,
                'intelligence': p.intelligence,
                'wisdom': p.wisdom,
                'charisma': p.charisma,
                'racial_used': p.racial_used,
                'skill_points': p.skill_points,
            })
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
    except Exception:
        pass

def load_game(path: str = 'rpg_save.json') -> Optional[dict]:
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None

# ------------- GUI Components -------------

class RPGGameGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Text-Based RPG - GUI Edition")
        self.root.geometry("1400x900")
        self.root.configure(bg='#2b2b2b')
        
        # Input handling
        self.current_input_callback = None
        self.waiting_for_input = False
        self.last_input = ""
        
        # Dice request tracking
        self.waiting_for_dice = False
        self.requested_dice_sides = None
        self.dice_prompt = ""
        self.pulse_animation_id = None
        
        # Create main layout
        self.create_main_layout()
        
        # Game state reference
        self.game_state = None
        
        # Auto-update mechanism
        self.auto_update_id = None
        self.start_auto_update()
    
    def create_main_layout(self):
        # Main container
        main_frame = tk.Frame(self.root, bg='#2b2b2b')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Left side container
        left_container = tk.Frame(main_frame, bg='#2b2b2b')
        left_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        # Top row of left container
        left_top_row = tk.Frame(left_container, bg='#2b2b2b')
        left_top_row.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        # Dice panel (left side of top row)
        self.dice_frame = tk.Frame(left_top_row, bg='#3b3b3b', relief=tk.RAISED, bd=2, width=150)
        self.dice_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        self.dice_frame.pack_propagate(False)  # Maintain fixed width
        
        self.create_dice_panel()
        
        # Game content frame (right side of top row)
        self.game_frame = tk.Frame(left_top_row, bg='#3b3b3b', relief=tk.RAISED, bd=2)
        self.game_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Battle stats panel (bottom left)
        self.battle_stats_frame = tk.Frame(left_container, bg='#3b3b3b', relief=tk.RAISED, bd=2, height=200)
        self.battle_stats_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))
        self.battle_stats_frame.pack_propagate(False)  # Maintain fixed height
        
        self.create_battle_stats_panel()
        
        # Game text area
        self.game_text = scrolledtext.ScrolledText(
            self.game_frame, 
            wrap=tk.WORD, 
            bg='#1e1e1e', 
            fg='white', 
            font=('Consolas', 11),
            height=40
        )
        self.game_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Input frame
        input_frame = tk.Frame(self.game_frame, bg='#3b3b3b')
        input_frame.pack(fill=tk.X, padx=10, pady=(0, 10))
        
        self.input_entry = tk.Entry(
            input_frame, 
            bg='#1e1e1e', 
            fg='white', 
            font=('Consolas', 11),
            insertbackground='white'
        )
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        self.input_entry.bind('<Return>', self.handle_input)
        
        self.send_button = tk.Button(
            input_frame, 
            text="Send", 
            command=self.handle_input,
            bg='#4a4a4a',
            fg='white',
            font=('Arial', 10)
        )
        self.send_button.pack(side=tk.RIGHT)
        
        # Right side - Character stats (30% width)
        self.stats_frame = tk.Frame(main_frame, bg='#3b3b3b', relief=tk.RAISED, bd=2, width=400)
        self.stats_frame.pack(side=tk.RIGHT, fill=tk.Y)
        self.stats_frame.pack_propagate(False)  # Maintain fixed width
        
        # Stats title
        stats_title = tk.Label(
            self.stats_frame, 
            text="CHARACTER STATS", 
            bg='#3b3b3b', 
            fg='white',
            font=('Arial', 14, 'bold')
        )
        stats_title.pack(pady=10)
        
        # Stats content area
        self.stats_text = scrolledtext.ScrolledText(
            self.stats_frame,
            wrap=tk.WORD,
            bg='#1e1e1e',
            fg='white',
            font=('Consolas', 9),
            width=45,
            height=50
        )
        self.stats_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
    
    def create_dice_panel(self):
        """Create the dice rolling panel"""
        # Dice title
        dice_title = tk.Label(
            self.dice_frame, 
            text="DICE ROLLER", 
            bg='#3b3b3b', 
            fg='white',
            font=('Arial', 12, 'bold')
        )
        dice_title.pack(pady=(10, 5))
        
        # Dice buttons frame
        dice_buttons_frame = tk.Frame(self.dice_frame, bg='#3b3b3b')
        dice_buttons_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Define dice types with colors
        dice_types = [
            ('d4', 4, '#FF6B6B'),    # Red
            ('d6', 6, '#4ECDC4'),    # Teal  
            ('d8', 8, '#45B7D1'),    # Blue
            ('d10', 10, '#96CEB4'),  # Green
            ('d12', 12, '#FFEAA7'),  # Yellow
            ('d20', 20, '#DDA0DD')   # Purple
        ]
        
        # Create dice buttons
        self.dice_buttons = {}
        for i, (dice_name, sides, color) in enumerate(dice_types):
            btn = tk.Button(
                dice_buttons_frame,
                text=f"🎲 {dice_name}",
                command=lambda s=sides, n=dice_name: self.roll_dice(s, n),
                bg=color,
                fg='black',
                font=('Arial', 10, 'bold'),
                width=10,
                height=1,
                relief=tk.RAISED,
                bd=3,
                activebackground='#FFFFFF',
                activeforeground='black'
            )
            btn.pack(fill=tk.X, pady=3)
            self.dice_buttons[dice_name] = btn
            
            # Add hover effects
            btn.bind('<Enter>', lambda e, b=btn, c=color: self.on_dice_hover(b, c))
            btn.bind('<Leave>', lambda e, b=btn, c=color: self.on_dice_leave(b, c))
        
        # Dice result display
        result_frame = tk.Frame(self.dice_frame, bg='#3b3b3b')
        result_frame.pack(fill=tk.X, padx=10, pady=10)
        
        tk.Label(
            result_frame,
            text="Last Roll:",
            bg='#3b3b3b',
            fg='white',
            font=('Arial', 10)
        ).pack()
        
        self.dice_result_label = tk.Label(
            result_frame,
            text="---",
            bg='#1e1e1e',
            fg='#FFD700',
            font=('Arial', 14, 'bold'),
            width=10,
            height=2,
            relief=tk.SUNKEN,
            bd=2
        )
        self.dice_result_label.pack(pady=5)
        
        # Roll history (last 5 rolls)
        history_frame = tk.Frame(self.dice_frame, bg='#3b3b3b')
        history_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        tk.Label(
            history_frame,
            text="Roll History:",
            bg='#3b3b3b',
            fg='white',
            font=('Arial', 9)
        ).pack()
        
        self.dice_history = scrolledtext.ScrolledText(
            history_frame,
            wrap=tk.WORD,
            bg='#1e1e1e',
            fg='white',
            font=('Consolas', 8),
            width=15,
            height=10
        )
        self.dice_history.pack(fill=tk.BOTH, expand=True, pady=5)
        self.dice_history.config(state=tk.DISABLED)
        
        # Initialize roll history list
        self.roll_history = []
    
    def create_battle_stats_panel(self):
        """Create the battle stats panel that shows party and enemy HP during combat"""
        # Battle stats title
        battle_title = tk.Label(
            self.battle_stats_frame, 
            text="⚔️ BATTLE STATUS ⚔️", 
            bg='#3b3b3b', 
            fg='#FFD700',
            font=('Arial', 14, 'bold')
        )
        battle_title.pack(pady=(10, 5))
        
        # Battle content frame
        battle_content = tk.Frame(self.battle_stats_frame, bg='#3b3b3b')
        battle_content.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Party stats (left side)
        party_frame = tk.Frame(battle_content, bg='#2b2b2b', relief=tk.SUNKEN, bd=2)
        party_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        party_label = tk.Label(
            party_frame,
            text="�️ PARTY MEMBERS 🛡️",
            bg='#2b2b2b',
            fg='#90EE90',  # Light green
            font=('Arial', 12, 'bold')
        )
        party_label.pack(pady=5)
        
        self.party_stats_text = tk.Text(
            party_frame,
            wrap=tk.WORD,
            bg='#1e1e1e',
            fg='white',
            font=('Consolas', 10),
            height=12,
            width=35
        )
        self.party_stats_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.party_stats_text.config(state=tk.DISABLED)
        
        # Enemy stats (right side)
        enemy_frame = tk.Frame(battle_content, bg='#2b2b2b', relief=tk.SUNKEN, bd=2)
        enemy_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        enemy_label = tk.Label(
            enemy_frame,
            text="👹 ENEMIES 👹",
            bg='#2b2b2b',
            fg='#FF6666',  # Light red
            font=('Arial', 12, 'bold')
        )
        enemy_label.pack(pady=5)
        
        self.enemy_stats_text = tk.Text(
            enemy_frame,
            wrap=tk.WORD,
            bg='#1e1e1e',
            fg='white',
            font=('Consolas', 10),
            height=12,
            width=35
        )
        self.enemy_stats_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        self.enemy_stats_text.config(state=tk.DISABLED)
        
        # Initially hide the battle stats panel
        self.battle_stats_frame.pack_forget()
        self.battle_active = False
    
    def show_battle_stats(self):
        """Show the battle stats panel during combat"""
        if not self.battle_active:
            self.battle_active = True
            self.battle_stats_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))
    
    def hide_battle_stats(self):
        """Hide the battle stats panel when not in combat"""
        if self.battle_active:
            self.battle_stats_frame.pack_forget()
            self.battle_active = False
    
    def update_battle_stats(self, party_members=None, enemies=None, target_enemy=None):
        """Update the battle stats display with current HP values and highlight target enemy"""
        # Ensure the battle stats panel exists and is ready
        if not hasattr(self, 'party_stats_text') or not hasattr(self, 'enemy_stats_text'):
            return
        
        # Make sure we have valid widgets
        try:
            # Test if widgets exist and are accessible
            self.party_stats_text.winfo_exists()
            self.enemy_stats_text.winfo_exists()
        except:
            # Widgets don't exist, skip update
            return
        
        # Update party stats
        try:
            self.party_stats_text.config(state=tk.NORMAL)
            self.party_stats_text.delete(1.0, tk.END)
            
            # Always add party header
            self.party_stats_text.insert(tk.END, "⚔️ PARTY ⚔️\n\n")
            
            # Show party information
            if not party_members or len(party_members) == 0:
                self.party_stats_text.insert(tk.END, "No party members found\n")
            else:
                for i, member in enumerate(party_members, 1):
                    # Ensure member has required attributes with better error handling
                    if hasattr(member, 'name'):
                        member_name = member.name
                    else:
                        member_name = f"Player {i}"
                    
                    if hasattr(member, 'hp'):
                        member_hp = member.hp
                    else:
                        member_hp = 0
                    
                    if hasattr(member, 'max_hp'):
                        member_max_hp = member.max_hp
                    else:
                        member_max_hp = 30  # Default max HP
                    
                    # Determine health status
                    if member_hp <= 0:
                        status_text = "💀 DEFEATED"
                    elif member_hp < member_max_hp * 0.3:
                        status_text = "🔴 CRITICAL"
                    elif member_hp < member_max_hp * 0.6:
                        status_text = "🟡 WOUNDED"
                    else:
                        status_text = "🟢 HEALTHY"
                    
                    # Create health bar visual
                    if member_max_hp > 0:
                        hp_percent = member_hp / member_max_hp
                    else:
                        hp_percent = 0
                    
                    bar_length = 15
                    filled_length = int(bar_length * hp_percent)
                    health_bar = "█" * filled_length + "░" * (bar_length - filled_length)
                    
                    # Add party member info with more details
                    level = getattr(member, 'level', 1)
                    armor = getattr(member, 'armor', 0)
                    gold_amt = member.inventory.get("Gold", {"qty":0})["qty"] if hasattr(member, 'inventory') else 0
                    
                    self.party_stats_text.insert(tk.END, f"📋 {member_name} (Lv.{level})\n")
                    self.party_stats_text.insert(tk.END, f"💚 HP: {member_hp}/{member_max_hp}\n")
                    self.party_stats_text.insert(tk.END, f"[{health_bar}]\n")
                    self.party_stats_text.insert(tk.END, f"{status_text}\n")
                    self.party_stats_text.insert(tk.END, f"🛡️ Armor: {armor}  💰 Gold: {gold_amt}g\n")
                    if i < len(party_members):  # Add spacing between members
                        self.party_stats_text.insert(tk.END, "\n")
            
            self.party_stats_text.config(state=tk.DISABLED)
        except Exception as e:
            print(f"Error updating party stats: {e}")
            return
        
        # Update enemy stats
        try:
            self.enemy_stats_text.config(state=tk.NORMAL)
            self.enemy_stats_text.delete(1.0, tk.END)
            
            # Always add enemy header
            self.enemy_stats_text.insert(tk.END, "👹 ENEMIES 👹\n\n")
            
            if enemies and len(enemies) > 0:
                for i, enemy in enumerate(enemies, 1):
                    # Ensure enemy has required data with better error handling
                    enemy_name = enemy.get('name', f'Enemy {i}')
                    enemy_hp = enemy.get('hp', 0)
                    enemy_max_hp = enemy.get('max_hp', enemy_hp if enemy_hp > 0 else 20)
                    enemy_level = enemy.get('level', 1)
                    
                    # Determine health status
                    if enemy_hp <= 0:
                        status_text = "💀 DEFEATED"
                    elif enemy_hp < enemy_max_hp * 0.3:
                        status_text = "🔴 CRITICAL"
                    elif enemy_hp < enemy_max_hp * 0.6:
                        status_text = "🟡 WOUNDED"
                    else:
                        status_text = "🟢 HEALTHY"
                    
                    # Create health bar visual
                    if enemy_max_hp > 0:
                        hp_percent = enemy_hp / enemy_max_hp
                    else:
                        hp_percent = 0
                    
                    bar_length = 15
                    filled_length = int(bar_length * hp_percent)
                    health_bar = "█" * filled_length + "░" * (bar_length - filled_length)
                    
                    # Add enemy info with more details
                    enemy_dmg = enemy.get('dmg', 'Unknown')
                    
                    # Check if this enemy is the current target
                    is_target = (target_enemy is not None and 
                               ((isinstance(target_enemy, dict) and target_enemy == enemy) or
                                (isinstance(target_enemy, str) and target_enemy == enemy_name) or
                                (isinstance(target_enemy, int) and target_enemy == i)))
                    
                    # Insert enemy info with highlighting if it's the target
                    if is_target:
                        # Use a highlighted background for the target
                        start_pos = self.enemy_stats_text.index(tk.END)
                        self.enemy_stats_text.insert(tk.END, f"🎯 {i}. {enemy_name} ◀ TARGET\n")
                        self.enemy_stats_text.insert(tk.END, f"� HP: {enemy_hp}/{enemy_max_hp}\n")
                        self.enemy_stats_text.insert(tk.END, f"[{health_bar}]\n")
                        self.enemy_stats_text.insert(tk.END, f"Lv.{enemy_level} - {status_text}\n")
                        self.enemy_stats_text.insert(tk.END, f"⚔️ Damage: {enemy_dmg}\n")
                        end_pos = self.enemy_stats_text.index(tk.END)
                        
                        # Apply target highlighting
                        self.enemy_stats_text.tag_add("target", start_pos, end_pos)
                        self.enemy_stats_text.tag_config("target", 
                                                       background="#FF6B6B", 
                                                       foreground="#FFFFFF",
                                                       font=('Consolas', 10, 'bold'))
                    else:
                        self.enemy_stats_text.insert(tk.END, f"�👹 {i}. {enemy_name}\n")
                        self.enemy_stats_text.insert(tk.END, f"💚 HP: {enemy_hp}/{enemy_max_hp}\n")
                        self.enemy_stats_text.insert(tk.END, f"[{health_bar}]\n")
                        self.enemy_stats_text.insert(tk.END, f"Lv.{enemy_level} - {status_text}\n")
                        self.enemy_stats_text.insert(tk.END, f"⚔️ Damage: {enemy_dmg}\n")
                    
                    if i < len(enemies):  # Add spacing between enemies
                        self.enemy_stats_text.insert(tk.END, "\n")
            else:
                self.enemy_stats_text.insert(tk.END, "No enemies found\n")
            
            self.enemy_stats_text.config(state=tk.DISABLED)
        except Exception as e:
            print(f"Error updating enemy stats: {e}")
    
    def on_dice_hover(self, button, original_color):
        """Handle dice button hover effect"""
        button.config(bg='#FFFFFF', relief=tk.RAISED, bd=4)
    
    def on_dice_leave(self, button, original_color):
        """Handle dice button leave effect"""
        button.config(bg=original_color, relief=tk.RAISED, bd=3)
    
    def highlight_requested_dice(self, sides):
        """Highlight the dice button that matches the requested roll"""
        # Cancel any existing pulse animations
        if hasattr(self, 'pulse_animation_id') and self.pulse_animation_id:
            self.root.after_cancel(self.pulse_animation_id)
            self.pulse_animation_id = None
            
        dice_name_map = {4: 'd4', 6: 'd6', 8: 'd8', 10: 'd10', 12: 'd12', 20: 'd20'}
        dice_name = dice_name_map.get(sides)
        
        if dice_name and dice_name in self.dice_buttons:
            button = self.dice_buttons[dice_name]
            # Make it glow bright green to indicate it's the requested dice
            button.config(bg='#00FF00', relief=tk.RIDGE, bd=5, font=('Arial', 10, 'bold'))
            # Add pulsing effect
            self._pulse_dice_button(button, 0)
    
    def _pulse_dice_button(self, button, pulse_count):
        """Create a pulsing effect for the highlighted dice button"""
        if self.waiting_for_dice and pulse_count < 20:  # Pulse for about 10 seconds
            # Alternate between bright green and yellow
            if pulse_count % 2 == 0:
                button.config(bg='#00FF00')  # Bright green
            else:
                button.config(bg='#FFFF00')  # Bright yellow
            
            # Schedule next pulse and store the ID so we can cancel it if needed
            self.pulse_animation_id = self.root.after(500, lambda: self._pulse_dice_button(button, pulse_count + 1))
        elif self.waiting_for_dice:
            # Keep it green after pulsing
            button.config(bg='#00FF00')
            self.pulse_animation_id = None
    
    def reset_dice_highlighting(self):
        """Reset all dice buttons to normal appearance"""
        # Cancel any active pulse animation
        if hasattr(self, 'pulse_animation_id') and self.pulse_animation_id:
            self.root.after_cancel(self.pulse_animation_id)
            self.pulse_animation_id = None
            
        dice_colors = {
            'd4': '#FFB6C1',    # Pink
            'd6': '#87CEEB',    # Sky blue  
            'd8': '#98FB98',    # Pale green
            'd10': '#F0E68C',   # Khaki
            'd12': '#FFEAA7',   # Yellow
            'd20': '#DDA0DD'    # Purple
        }
        
        for dice_name, button in self.dice_buttons.items():
            original_color = dice_colors.get(dice_name, '#CCCCCC')
            button.config(bg=original_color, relief=tk.RAISED, bd=3)
    
    def roll_dice(self, sides, dice_name):
        """Roll a dice and display the result with animation"""
        # Animation effect - show rolling
        self.dice_result_label.config(text=f"{dice_name}\n🎲", fg='#FF6B6B')
        self.root.update()
        self.root.after(100)  # Brief pause for effect
        
        # Roll the dice
        result = random.randint(1, sides)
        
        # Determine result color based on roll
        if result == sides:  # Max roll
            result_color = '#FFD700'  # Gold
        elif result == 1:  # Min roll  
            result_color = '#FF6B6B'  # Red
        else:
            result_color = '#90EE90'  # Light green
        
        # Update the result display
        self.dice_result_label.config(text=f"{dice_name}\n{result}", fg=result_color)
        
        # Check if we're waiting for this specific dice type
        if self.waiting_for_dice and self.requested_dice_sides == sides and self.waiting_for_input:
            # Automatically submit this dice result
            self.last_input = str(result)
            self.waiting_for_input = False
            self.waiting_for_dice = False
            self.requested_dice_sides = None
            self.reset_dice_highlighting()
            self.write_text(f"✅ Automatically used {dice_name} roll: {result}")
            return
        
        # Add to history with timestamp
        import time
        timestamp = time.strftime("%H:%M")
        self.roll_history.append(f"{timestamp} {dice_name}: {result}")
        if len(self.roll_history) > 20:  # Keep last 20 rolls
            self.roll_history.pop(0)
        
        # Update history display
        self.dice_history.config(state=tk.NORMAL)
        self.dice_history.delete(1.0, tk.END)
        for roll in reversed(self.roll_history):  # Show newest first
            self.dice_history.insert(tk.END, roll + "\n")
        self.dice_history.config(state=tk.DISABLED)
        self.dice_history.see(tk.END)
        
        # Also write to game text with special formatting
        if result == sides:
            self.write_text(f"🎲 CRITICAL! Rolled {dice_name}: {result} (MAX!)", "#FFD700")
        elif result == 1:
            self.write_text(f"🎲 Rolled {dice_name}: {result} (fumble...)", "#FF6B6B")
        else:
            self.write_text(f"🎲 Rolled {dice_name}: {result}", "#90EE90")
    
    def write_text(self, text, color='white'):
        """Write text to the game area"""
        self.game_text.config(state=tk.NORMAL)
        
        # Insert text with color
        start_pos = self.game_text.index(tk.END + "-1c")
        self.game_text.insert(tk.END, text + "\n")
        end_pos = self.game_text.index(tk.END + "-1c")
        
        # Apply color
        tag_name = f"color_{color.replace('#', '')}"
        self.game_text.tag_add(tag_name, start_pos, end_pos)
        self.game_text.tag_config(tag_name, foreground=color)
        
        self.game_text.config(state=tk.DISABLED)
        self.game_text.see(tk.END)
    
    def handle_input(self, event=None):
        """Handle user input"""
        user_input = self.input_entry.get().strip()
        self.input_entry.delete(0, tk.END)
        
        if not user_input:
            return
        
        # Display user input
        self.write_text(f"> {user_input}", "#FFFF00")
        
        # Store input and notify waiting thread
        self.last_input = user_input
        self.waiting_for_input = False
        
        # Reset dice highlighting if we were waiting for dice input
        if self.waiting_for_dice:
            self.waiting_for_dice = False
            self.requested_dice_sides = None
            self.reset_dice_highlighting()
        
        # Process input if callback is set
        if self.current_input_callback:
            try:
                self.current_input_callback(user_input)
            except Exception as e:
                self.write_text(f"Error: {e}", "#FF0000")
    
    def wait_for_input(self, prompt=""):
        """Wait for user input (blocking)"""
        if prompt:
            self.write_text(prompt)
        
        # Check if this is a dice roll request
        import re
        dice_match = re.search(r'Roll a d(\d+)', prompt)
        if dice_match:
            self.waiting_for_dice = True
            self.requested_dice_sides = int(dice_match.group(1))
            self.dice_prompt = prompt
            self.highlight_requested_dice(self.requested_dice_sides)
            self.write_text(f"💡 TIP: Click the d{self.requested_dice_sides} button to automatically use that roll!")
        else:
            self.waiting_for_dice = False
            self.requested_dice_sides = None
            self.reset_dice_highlighting()
        
        self.waiting_for_input = True
        self.last_input = ""
        
        # Process GUI events until input is received
        timeout_counter = 0
        max_timeout = 30000  # 5 minutes timeout (30000 * 10ms)
        
        try:
            while self.waiting_for_input and self.root.winfo_exists() and timeout_counter < max_timeout:
                self.root.update()
                self.root.after(10)  # Small delay to prevent high CPU usage
                timeout_counter += 1
        except tk.TclError:
            # Handle case where GUI is closed
            self.write_text("GUI connection lost, falling back to console mode")
            return input(prompt if prompt else "")
        
        if timeout_counter >= max_timeout:
            self.write_text("Input timeout - please try again")
            return ""
        
        return self.last_input
    
    def update_stats_display(self, game_state):
        """Update the character stats display"""
        self.game_state = game_state
        
        self.stats_text.config(state=tk.NORMAL)
        self.stats_text.delete(1.0, tk.END)
        
        if not game_state.players:
            self.stats_text.insert(tk.END, "No characters created yet.")
            self.stats_text.config(state=tk.DISABLED)
            return
        
        # Color scheme for rarities
        rarity_colors = {
            'Common': '#FFFFFF',
            'Uncommon': '#1EFF00', 
            'Rare': '#0080FF',
            'Epic': '#C000FF',
            'Legendary': '#FFB000',
            'Mythic': '#FF2020'
        }
        
        for i, player in enumerate(game_state.players):
            if i > 0:
                self.stats_text.insert(tk.END, "\n" + "="*40 + "\n")
            
            # Character basic info
            self.stats_text.insert(tk.END, f"🏴 {player.name}\n", "name")
            self.stats_text.insert(tk.END, f"Race: {player.race}\n")
            self.stats_text.insert(tk.END, f"Class: {player.cls}\n")
            self.stats_text.insert(tk.END, f"Subclass: {player.subclass}\n")
            self.stats_text.insert(tk.END, f"Level: {player.level}\n")
            
            # Health and XP
            hp_color = "#FF6666" if player.hp < player.max_hp * 0.3 else "#90EE90"
            self.stats_text.insert(tk.END, f"\n💚 HP: {player.hp}/{player.max_hp}\n", "health")
            self.stats_text.insert(tk.END, f"🛡️ Armor: {player.armor}\n")
            self.stats_text.insert(tk.END, f"⭐ XP: {player.xp}/{player.xp_to_next}\n")
            
            # Gold
            gold = player.inventory.get("Gold", {"qty": 0})["qty"]
            self.stats_text.insert(tk.END, f"💰 Gold: {gold}\n")
            
            # Ability Scores
            self.stats_text.insert(tk.END, f"\n📊 ABILITY SCORES:\n", "header")
            self.stats_text.insert(tk.END, f"STR: {player.strength:2d}  DEX: {player.dexterity:2d}\n")
            self.stats_text.insert(tk.END, f"CON: {player.constitution:2d}  INT: {player.intelligence:2d}\n")
            self.stats_text.insert(tk.END, f"WIS: {player.wisdom:2d}  CHA: {player.charisma:2d}\n")
            
            # Equipment
            self.stats_text.insert(tk.END, f"\n⚔️ EQUIPMENT:\n", "header")
            
            # Show all equipment slots
            for slot in ["Weapon", "Armor", "Necklace", "Ring1", "Ring2"]:
                gear = player.gear.get(slot)
                
                # Display slot with proper names
                display_name = slot
                if slot == "Ring1":
                    display_name = "Ring 1"
                elif slot == "Ring2":
                    display_name = "Ring 2"
                
                if gear:
                    gear_text = f"{display_name}: {gear.name}"
                    
                    # Add modifier information for all gear types
                    if gear.type == "Weapon":
                        # Show actual weapon damage (includes level progression) and weapon level
                        if hasattr(gear, 'level_damage') and gear.level_damage is not None:
                            damage = gear.level_damage
                        else:
                            # Fallback to rarity-based damage if no level_damage
                            rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
                            damage = rarity_bonuses.get(gear.rarity, 1)
                        
                        weapon_level = getattr(gear, 'level', 1)
                        if weapon_level > 1:
                            gear_text += f" Lv.{weapon_level}, +{damage} dmg"
                        else:
                            gear_text += f", +{damage} dmg"
                    elif gear.type == "Armor":
                        # Show armor stat bonuses
                        if gear.stat_bonus:
                            stat_text = ", ".join([f"+{v} {k}" for k, v in gear.stat_bonus.items()])
                            gear_text += f" ({stat_text})"
                        else:
                            # Fallback to rarity-based armor bonus if no stat bonus
                            rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
                            bonus = rarity_bonuses.get(gear.rarity, 1)
                            gear_text += f", +{bonus} Armor"
                    elif gear.type == "Jewelry" and gear.stat_bonus:
                        # Show jewelry stat bonuses
                        stat_text = ", ".join([f"+{v} {k}" for k, v in gear.stat_bonus.items()])
                        gear_text += f" ({stat_text})"
                    
                    self.stats_text.insert(tk.END, f"{gear_text}\n", f"rarity_{gear.rarity}")
                else:
                    self.stats_text.insert(tk.END, f"{display_name}: None\n")
            
            # Attacks (show first 5)
            if player.attacks:
                self.stats_text.insert(tk.END, f"\n⚡ ATTACKS:\n", "header")
                for attack in player.attacks[:5]:
                    # Clean up attack name for display
                    clean_attack = attack.split(' - ')[0] if ' - ' in attack else attack
                    stat_display = get_spell_stat_display(attack, player.cls)
                    self.stats_text.insert(tk.END, f"• {clean_attack} {stat_display}\n")
                if len(player.attacks) > 5:
                    self.stats_text.insert(tk.END, f"...and {len(player.attacks) - 5} more\n")
            
            # Inventory (show all items sorted)
            if player.inventory:
                # Filter out Gold and get sorted items
                filtered_inv = {k: v for k, v in player.inventory.items() if k != "Gold"}
                if filtered_inv:
                    sorted_inv = sorted_items(filtered_inv)
                    self.stats_text.insert(tk.END, f"\n🎒 INVENTORY (sorted Common→Uncommon→Rare→Epic→Legendary→Mythic):\n", "header")
                    
                    for rarity, item_name, qty in sorted_inv:
                        self.stats_text.insert(tk.END, f"{item_name} x{qty}\n", f"rarity_{rarity}")
                else:
                    self.stats_text.insert(tk.END, f"\n🎒 INVENTORY: Empty\n", "header")
        
        # Configure text tags for colors
        self.stats_text.tag_config("name", foreground="#FFD700", font=('Consolas', 9, 'bold'))
        self.stats_text.tag_config("health", foreground="#90EE90")
        self.stats_text.tag_config("header", foreground="#87CEEB", font=('Consolas', 9, 'bold'))
        
        # Rarity colors
        for rarity, color in rarity_colors.items():
            self.stats_text.tag_config(f"rarity_{rarity}", foreground=color)
        
        self.stats_text.config(state=tk.DISABLED)
    
    def start_auto_update(self):
        """Start the automatic GUI stats update cycle"""
        self.auto_update_stats()
    
    def auto_update_stats(self):
        """Automatically update the stats display periodically"""
        if self.game_state:
            self.update_stats_display(self.game_state)
        
        # Schedule next update in 2 seconds (2000 milliseconds)
        self.auto_update_id = self.root.after(2000, self.auto_update_stats)
    
    def stop_auto_update(self):
        """Stop the automatic update cycle"""
        if self.auto_update_id:
            self.root.after_cancel(self.auto_update_id)
            self.auto_update_id = None
    
    def force_immediate_update(self, game_state=None):
        """Force an immediate update of the stats display"""
        if game_state:
            self.game_state = game_state
        if self.game_state:
            self.update_stats_display(self.game_state)

# ANSI to GUI color mapping
ANSI_TO_GUI_COLORS = {
    '\033[0m': '#FFFFFF',     # Reset to white
    '\033[37m': '#FFFFFF',    # Common (white)
    '\033[92m': '#1EFF00',    # Uncommon (bright green)
    '\033[94m': '#0080FF',    # Rare (bright blue)
    '\033[95m': '#C000FF',    # Epic (bright magenta)
    '\033[93m': '#FFB000',    # Legendary (yellow/gold)
    '\033[91m': '#FF2020',    # Mythic (bright red)
    # Combat colors
    '\033[32m': '#228B22',    # Party attack (dark green)
    '\033[31m': '#B22222',    # Enemy attack (dark red)
    # Additional common ANSI codes that might appear
    '\033[39m': '#FFFFFF',    # Default foreground color
    '\033[m': '#FFFFFF',      # Reset (shorter form)
}

def parse_ansi_text(text):
    """Parse ANSI color codes and return list of (text, color) tuples"""
    try:
        # Find all ANSI color codes
        ansi_pattern = r'\033\[[0-9;]*m'
        parts = re.split(f'({ansi_pattern})', text)
        
        result = []
        current_color = '#FFFFFF'  # Default white
        
        for part in parts:
            if not part:  # Skip empty parts
                continue
            elif part in ANSI_TO_GUI_COLORS:
                current_color = ANSI_TO_GUI_COLORS[part]
            elif not re.match(ansi_pattern, part):
                # This is actual text, not an ANSI code
                result.append((part, current_color))
        
        return result
    except Exception:
        # Fallback: return the text as-is with default color if parsing fails
        return [(text, '#FFFFFF')]

# GUI wrapper functions to override console I/O
def gui_print(*args, **kwargs):
    """Override print function to write to GUI with ANSI color support"""
    global gui_instance
    if gui_instance:
        try:
            text = ' '.join(str(arg) for arg in args)
            
            # Check if text contains ANSI codes
            if '\033[' in text:
                # Parse ANSI color codes
                parsed_parts = parse_ansi_text(text)
                
                if parsed_parts:
                    # Write each colored part separately
                    gui_instance.game_text.config(state=tk.NORMAL)
                    for part_text, color in parsed_parts:
                        if part_text:  # Write all text, including spaces
                            start_pos = gui_instance.game_text.index(tk.END + "-1c")
                            gui_instance.game_text.insert(tk.END, part_text)
                            end_pos = gui_instance.game_text.index(tk.END + "-1c")
                            
                            # Apply color safely
                            try:
                                tag_name = f"color_{color.replace('#', '').replace(' ', '_')}"
                                gui_instance.game_text.tag_add(tag_name, start_pos, end_pos)
                                gui_instance.game_text.tag_config(tag_name, foreground=color)
                            except Exception:
                                # If color application fails, continue without color
                                pass
                    
                    # Add newline at the end
                    gui_instance.game_text.insert(tk.END, "\n")
                    gui_instance.game_text.config(state=tk.DISABLED)
                    gui_instance.game_text.see(tk.END)
                    return
            
            # Fallback to regular write_text if no ANSI codes found
            gui_instance.write_text(text)
        except Exception:
            # Ultimate fallback - use original print if GUI fails
            _orig_print(*args, **kwargs)
    else:
        _orig_print(*args, **kwargs)

def gui_input(prompt=""):
    """Override input function to get input from GUI"""
    global gui_instance
    if gui_instance:
        try:
            result = gui_instance.wait_for_input(prompt)
            if result is None or result == "":
                # GUI input failed, fall back to console
                gui_instance.write_text("Input failed, switching to console mode...")
                return input(prompt if prompt else "")
            return result
        except Exception as e:
            gui_instance.write_text(f"GUI input error: {e}")
            return input(prompt if prompt else "")
    else:
        return input(prompt)

def start_gui_mode():
    """Start the game in GUI mode"""
    global gui_instance
    
    if not GUI_AVAILABLE:
        print("GUI mode not available. tkinter is not installed.")
        return False
    
    root = tk.Tk()
    gui_instance = RPGGameGUI(root)
    
    # Override print and input functions
    builtins.print = gui_print
    global ask
    ask = gui_input
    
    # Start the game in a separate thread to avoid blocking GUI
    import threading
    
    def run_game():
        try:
            # Initialize game
            gs = GameState()
            
            # Run setup
            pick_dice(gs)
            pick_color(gs)
            human_count, npc_count = pick_party(gs)
            pick_difficulty(gs)
            pick_players_and_inventory(gs, human_count, npc_count)
            refresh_daily(gs)
            
            # Give starting gold to first player if none
            if "Gold" not in gs.players[0].inventory:
                ensure_item(gs.players[0].inventory, "Gold", "Common", 100)
            
            print("\nSetup complete — entering town.")
            
            # Update GUI with initial stats
            gui_instance.update_stats_display(gs)
            
            # Start town menu
            town_menu(gs)
            
        except Exception as e:
            gui_instance.write_text(f"Game error: {e}", "#FF0000")
    
    game_thread = threading.Thread(target=run_game, daemon=True)
    game_thread.start()
    
    # Add cleanup handler for when GUI window is closed
    def on_closing():
        gui_instance.stop_auto_update()  # Stop the auto-update timer
        root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    
    # Start GUI main loop
    root.mainloop()
    return True

# ------------- Data -------------

RACES = {
    "Aasimar":"Radiant-blooded protectors with celestial heritage.",
    "Dragonborn":"Scaled warriors with elemental breath.",
    "Dwarf":"Stout, hardy, masters of metal and stone.",
    "Elf":"Graceful, keen senses, long-lived.",
    "Gnome":"Clever tinkerers with sharp minds.",
    "Goliath":"Towering, competitive mountain-folk.",
    "Halfling":"Nimble, lucky, small of stature.",
    "Half-Elf":"Versatile charm between human and elf.",
    "Half-Orc":"Fierce, relentless, born survivors.",
    "Human":"Adaptable, ambitious, everywhere.",
    "Orc":"Brutal strength, iron will.",
    "Tiefling":"Infernal-blooded with fiendish talent.",
    "Aarakocra":"Avian explorers swift and sky-wise.",
    "Astral Elf":"Starlit wanderers of the silver void.",
    "Autognome":"Clockwork minds in metal bodies.",
    "Bugbear":"Sneaky brutes with long reach.",
    "Centaur":"Swift skirmishers of open plains.",
    "Changeling":"Shapeshifters with fluid identity.",
    "Deep Gnome":"Stone-canny gnomes from below.",
    "Dhampir":"Half-undead, hungry and quick.",
    "Duergar":"Grim deep dwarves with cruel grit.",
    "Eladrin":"Season-touched elves of shifting moods.",
    "Fairy":"Tiny fey with sparkling magic.",
    "Firbolg":"Gentle forest giants with druidic knack.",
    "Genasi":"Elementally infused: air, earth, fire, water.",
    "Giff":"Hippo-headed musketeers with style.",
    "Githyanki":"Astral raiders, proud blade-mages.",
    "Githzerai":"Monastic psions of limbo’s stillness.",
    "Goblin":"Clever scavengers with sharp wits.",
    "Hadozee":"Gliding sailors, nimble riggers.",
    "Harengon":"Rabbitfolk with boundless bounce.",
    "Hexblood":"Witch-marked, touched by hags.",
    "Hobgoblin":"Disciplined soldiers, iron law.",
    "Kalashtar":"Dream-bonded, calm and psychic.",
    "Kender":"Curious, fearless, and light-fingered.",
    "Kenku":"Mimic-voiced, flightless corvids.",
    "Kobold":"Cunning trapmakers and pack fighters.",
    "Leonin":"Lionhearted hunters with thunderous roars.",
    "Lizardfolk":"Cold logic, survivalists born.",
    "Loxodon":"Elephantine sages with steady hands.",
    "Minotaur":"Labyrinth-born chargers with horns.",
    "Owlin":"Nocturnal scholars with silent grace.",
    "Plasmoid":"Amorphous oozefolk, adaptable.",
    "Reborn":"Returned from death with fragments of life.",
    "Satyr":"Revelers, swift and persuasive.",
    "Sea Elf":"Wave-wise elves of the deeps.",
    "Shadar-kai":"Shadow-forged elves bound to gloom.",
    "Shifter":"Bestial changers, quick and fierce.",
    "Simic Hybrid":"Bio-crafted with useful adaptations.",
    "Tabaxi":"Catfolk wanderers, swift and curious.",
    "Thri-kreen":"Chitin-clad hunters with extra arms.",
    "Tortle":"Shell-backed travelers, serene.",
    "Triton":"Sea-borne guardians with command of water.",
    "Vedalken":"Analytical, calm inventors.",
    "Verdan":"Mutable goblinkin with optimism.",
    "Warforged":"Constructed soldiers seeking purpose.",
    "Yuan-ti":"Serpentine schemers with subtle venom.",
}

CLASSES = {
    "Artificer":["Armorer","Alchemist","Artillerist","Battle Smith"],
    "Barbarian":["Berserker","Totem Warrior","Ancestral Guardian","Storm Herald","Zealot","Beast","Wild Soul","Battlerager"],
    "Bard":["College of Lore","College of Valor","College of Creation","College of Glamor","College of Swords","College of Whispers","College of Eloquence","College of Spirits"],
    "Cleric":["Knowledge Domain","Life Domain","Light Domain","Nature Domain","Tempest Domain","Trickery Domain","War Domain","Death Domain","Twilight Domain","Order Domain","Forge Domain","Grave Domain","Peace Domain","Arcane Domain"],
    "Druid":["Circle of the Land","Circle of the Moon","Circle of Dreams","Circle of the Shepherd","Circle of Spores","Circle of Stars","Circle of Wildfire"],
    "Fighter":["Champion","Battle Master","Eldritch Knight","Arcane Archer","Cavalier","Samurai","Psi Warrior","Rune Knight","Echo Fighter","Purple Dragon Knight"],
    "Monk":["Way of the Open Hand","Way of the Shadow","Way of the Four Elements","Way of Mercy","Way of the Astral Self","Way of the Drunken Master","Way of the Kensei","Way of the Sun Soul","Way of Long Death","Way of the Ascendant Dragon"],
    "Paladin":["Oath of Devotion","Oath of the Ancients","Oath of Vengeance","Oathbreaker","Oath of Conquest","Oath of Redemption","Oath of Glory","Oath of the Watchers","Oath of the Crown"],
    "Ranger":["Fey Wanderer","Swarmkeeper","Gloom Stalker","Horizon Walker","Monster Slayer","Hunter","Beast Master","Drakewarden"],
    "Rogue":["Thief","Assassin","Arcane Trickster","Inquisitive","Mastermind","Scout","Swashbuckler","Phantom","Soulknife"],
    "Sorcerer":["Aberrant Mind","Clockwork Soul","Divine Soul","Shadow Magic","Storm Sorcery","Draconic Bloodline","Wild Magic"],
    "Warlock":["The Archfey","The Fiend","The Great Old One","The Celestial","Undying","The Hexblade","The Fathomless","The Genie","The Undead"],
    "Wizard":["School of Abjuration","School of Conjuration","School of Divination","School of Enchantment","School of Evocation","School of Illusion","School of Necromancy","School of Transmutation","School of Graviturgy","School of Chronurgy","War Magic","Bladesinging","Order of Scribes"],
}

MELEE_WEAPONS = [
    "Club","Great Club","Dagger","Short Sword","Long Sword","Great Sword","Rapier","Halberd","Lance",
    "Light Hammer","Warhammer","Hand Axe","Battle Axe","Great Axe","Javelin","Maul","Morningstar","Pike",
    "Scimitar","Trident","War Pick","Whip","Mace","Quarterstaff","Sickle","Spear","Flail","Glaive"
]
RANGED_WEAPONS = ["Hand Crossbow","Crossbow","Short Bow","Long Bow","Dart","Blowgun","Slingshot"]

WEAPON_BASE_DICE = {
    "Dagger":4, "Short Sword":6, "Long Sword":8, "Great Sword":12, "Rapier":8,
    "Warhammer":10, "Battle Axe":10, "Great Axe":12, "Maul":12, "Spear":6,
    "Quarterstaff":6, "Mace":6, "Halberd":10, "Glaive":10, "Pike":10,
    "Club":4, "Great Club":8, "Light Hammer":4, "Hand Axe":6, "Javelin":6,
    "Morningstar":8, "Scimitar":6, "Trident":6, "War Pick":8, "Whip":4, "Sickle":4, "Flail":8,
    "Lance":10,
    "Hand Crossbow":6, "Crossbow":8, "Short Bow":6, "Long Bow":8, "Dart":4, "Blowgun":4, "Slingshot":4,
    # Mythic weapons - ultra powerful
    "Worldrender Blade":20, "Voidcaller Staff":16, "Genesis Hammer":20, "Starfall Bow":16, "Omnislayer Dagger":14,
    "Realitys Edge":20, "Divine Executioner":18, "Cosmic Ripper":16, "Eternity Cleaver":20, "Chaos Incarnate":18
}

# Comprehensive armor and jewelry system with skill bonuses and health buffs
ARMOR_ITEMS = {
    "Common": [
        # 20 Common armors - 1 buff each
        {"name": "Leather Jerkin", "stats": {"strength": 1}},
        {"name": "Padded Vest", "stats": {"dexterity": 1}},
        {"name": "Cloth Robes", "stats": {"constitution": 1}},
        {"name": "Traveler's Cloak", "stats": {"intelligence": 1}},
        {"name": "Hunter's Vest", "stats": {"wisdom": 1}},
        {"name": "Merchant's Coat", "stats": {"charisma": 1}},
        {"name": "Sturdy Tunic", "stats": {"max_hp": 5}},
        {"name": "Simple Bracers", "stats": {"strength": 1}},
        {"name": "Light Padding", "stats": {"dexterity": 1}},
        {"name": "Wool Garments", "stats": {"constitution": 1}},
        {"name": "Scholar's Robe", "stats": {"intelligence": 1}},
        {"name": "Acolyte's Vestments", "stats": {"wisdom": 1}},
        {"name": "Performer's Garb", "stats": {"charisma": 1}},
        {"name": "Thick Hide Vest", "stats": {"max_hp": 8}},
        {"name": "Reinforced Tunic", "stats": {"strength": 1}},
        {"name": "Nimble Wraps", "stats": {"dexterity": 1}},
        {"name": "Hardy Cloak", "stats": {"constitution": 1}},
        {"name": "Apprentice Robes", "stats": {"intelligence": 1}},
        {"name": "Pilgrim's Garb", "stats": {"wisdom": 1}},
        {"name": "Noble's Outfit", "stats": {"charisma": 1}}
    ],
    "Uncommon": [
        # 20 Uncommon armors - 1 better buff each
        {"name": "Quality Leather", "stats": {"strength": 2}},
        {"name": "Reinforced Vest", "stats": {"dexterity": 2}},
        {"name": "Studded Jerkin", "stats": {"constitution": 2}},
        {"name": "Enchanted Robes", "stats": {"intelligence": 2}},
        {"name": "Mystic Cloak", "stats": {"wisdom": 2}},
        {"name": "Elegant Coat", "stats": {"charisma": 2}},
        {"name": "Vitality Armor", "stats": {"max_hp": 12}},
        {"name": "Warrior's Bracers", "stats": {"strength": 2}},
        {"name": "Agile Padding", "stats": {"dexterity": 2}},
        {"name": "Endurance Vest", "stats": {"constitution": 2}},
        {"name": "Sage's Vestments", "stats": {"intelligence": 2}},
        {"name": "Oracle's Cloak", "stats": {"wisdom": 2}},
        {"name": "Charming Attire", "stats": {"charisma": 2}},
        {"name": "Hearty Mail", "stats": {"max_hp": 15}},
        {"name": "Might Jerkin", "stats": {"strength": 2}},
        {"name": "Swift Wraps", "stats": {"dexterity": 2}},
        {"name": "Stalwart Armor", "stats": {"constitution": 2}},
        {"name": "Learned Robes", "stats": {"intelligence": 2}},
        {"name": "Insightful Garb", "stats": {"wisdom": 2}},
        {"name": "Dazzling Vest", "stats": {"charisma": 2}}
    ],
    "Rare": [
        # 20 Rare armors - 1 or 2 buffs each
        {"name": "Masterwork Chainmail", "stats": {"strength": 2, "constitution": 1}},
        {"name": "Shadow Leather", "stats": {"dexterity": 3}},
        {"name": "Fortified Plate", "stats": {"constitution": 2, "max_hp": 10}},
        {"name": "Arcane Vestments", "stats": {"intelligence": 2, "wisdom": 1}},
        {"name": "Celestial Robes", "stats": {"wisdom": 3}},
        {"name": "Royal Regalia", "stats": {"charisma": 2, "intelligence": 1}},
        {"name": "Lifeward Armor", "stats": {"max_hp": 20}},
        {"name": "Berserker's Mail", "stats": {"strength": 2, "dexterity": 1}},
        {"name": "Phantom Cloak", "stats": {"dexterity": 2, "wisdom": 1}},
        {"name": "Ironhide Vest", "stats": {"constitution": 3}},
        {"name": "Mindshield Robes", "stats": {"intelligence": 2, "charisma": 1}},
        {"name": "Seer's Mantle", "stats": {"wisdom": 2, "intelligence": 1}},
        {"name": "Diplomat's Armor", "stats": {"charisma": 3}},
        {"name": "Vigor Mail", "stats": {"constitution": 1, "max_hp": 15}},
        {"name": "Titan Bracers", "stats": {"strength": 3}},
        {"name": "Windwalker Vest", "stats": {"dexterity": 3}},
        {"name": "Stoneskin Armor", "stats": {"constitution": 2, "strength": 1}},
        {"name": "Archscholar Robes", "stats": {"intelligence": 3}},
        {"name": "Prophet's Garb", "stats": {"wisdom": 2, "charisma": 1}},
        {"name": "Sovereign Plate", "stats": {"charisma": 2, "constitution": 1}}
    ],
    "Epic": [
        # 20 Epic armors - 1 or 2 better buffs each
        {"name": "Dragonscale Mail", "stats": {"strength": 3, "constitution": 2}},
        {"name": "Voidwalker Leather", "stats": {"dexterity": 4}},
        {"name": "Aegis Plate", "stats": {"constitution": 3, "max_hp": 20}},
        {"name": "Astral Vestments", "stats": {"intelligence": 3, "wisdom": 2}},
        {"name": "Divine Mantle", "stats": {"wisdom": 4}},
        {"name": "Empress Regalia", "stats": {"charisma": 3, "intelligence": 2}},
        {"name": "Eternal Vigor Mail", "stats": {"max_hp": 30}},
        {"name": "Warlord's Plate", "stats": {"strength": 3, "charisma": 1}},
        {"name": "Ghoststep Armor", "stats": {"dexterity": 3, "wisdom": 2}},
        {"name": "Adamant Vest", "stats": {"constitution": 4}},
        {"name": "Archmage Robes", "stats": {"intelligence": 4}},
        {"name": "Oracle's Vestments", "stats": {"wisdom": 3, "intelligence": 2}},
        {"name": "Crown Jewel Armor", "stats": {"charisma": 4}},
        {"name": "Lifeguard Mail", "stats": {"constitution": 2, "max_hp": 25}},
        {"name": "Champion's Plate", "stats": {"strength": 4}},
        {"name": "Stormwind Cloak", "stats": {"dexterity": 3, "constitution": 1}},
        {"name": "Fortress Armor", "stats": {"constitution": 3, "strength": 2}},
        {"name": "Cosmic Robes", "stats": {"intelligence": 3, "charisma": 2}},
        {"name": "Transcendent Garb", "stats": {"wisdom": 3, "charisma": 1}},
        {"name": "Imperial Plate", "stats": {"charisma": 3, "strength": 1}}
    ],
    "Legendary": [
        # 10 Legendary armors - 2 or 3 buffs each
        {"name": "Ancient Dragon Plate", "stats": {"strength": 4, "constitution": 3, "max_hp": 25}},
        {"name": "Shadowlord's Armor", "stats": {"dexterity": 4, "wisdom": 3}},
        {"name": "Titan's Aegis", "stats": {"constitution": 5, "strength": 2}},
        {"name": "Starweaver Vestments", "stats": {"intelligence": 4, "wisdom": 3, "charisma": 2}},
        {"name": "Celestial Guardian Mail", "stats": {"wisdom": 4, "constitution": 3}},
        {"name": "Divine Emperor Regalia", "stats": {"charisma": 4, "intelligence": 3, "strength": 2}},
        {"name": "Immortal's Embrace", "stats": {"max_hp": 40, "constitution": 3}},
        {"name": "Worldbreaker Plate", "stats": {"strength": 5, "dexterity": 2}},
        {"name": "Voidmaster's Cloak", "stats": {"dexterity": 4, "intelligence": 3, "wisdom": 2}},
        {"name": "Phoenix Rebirth Armor", "stats": {"constitution": 4, "wisdom": 3, "max_hp": 30}}
    ],
    "Mythic": [
        # 5 Mythic armors - 5 or 6 buffs each
        {"name": "Armor of Absolute Power", "stats": {"strength": 6, "constitution": 5, "dexterity": 4, "charisma": 3, "max_hp": 50}},
        {"name": "Cosmic Transcendence Mail", "stats": {"intelligence": 6, "wisdom": 5, "charisma": 4, "constitution": 3, "max_hp": 40}},
        {"name": "Reality Shaper's Plate", "stats": {"strength": 5, "dexterity": 5, "constitution": 4, "intelligence": 3, "wisdom": 3, "max_hp": 35}},
        {"name": "Divine Avatar Vestments", "stats": {"wisdom": 6, "charisma": 5, "intelligence": 4, "constitution": 4, "max_hp": 45}},
        {"name": "Omnipotent Guardian Aegis", "stats": {"constitution": 6, "strength": 5, "wisdom": 4, "dexterity": 3, "charisma": 3, "max_hp": 60}}
    ]
}

# Jewelry definitions - necklaces and rings with stat bonuses
JEWELRY_ITEMS = {
    "Common": {
        "necklaces": [
            # 20 Common necklaces - 1 buff each
            {"name": "Simple Chain", "stats": {"strength": 1}},
            {"name": "Leather Cord", "stats": {"dexterity": 1}},
            {"name": "Iron Pendant", "stats": {"constitution": 1}},
            {"name": "Copper Amulet", "stats": {"intelligence": 1}},
            {"name": "Wooden Symbol", "stats": {"wisdom": 1}},
            {"name": "Glass Bead Necklace", "stats": {"charisma": 1}},
            {"name": "Health Charm", "stats": {"max_hp": 3}},
            {"name": "Warrior's Torc", "stats": {"strength": 1}},
            {"name": "Scout's Chain", "stats": {"dexterity": 1}},
            {"name": "Hardy Amulet", "stats": {"constitution": 1}},
            {"name": "Scholar's Pendant", "stats": {"intelligence": 1}},
            {"name": "Wise Medallion", "stats": {"wisdom": 1}},
            {"name": "Speaker's Chain", "stats": {"charisma": 1}},
            {"name": "Vitality Charm", "stats": {"max_hp": 5}},
            {"name": "Bronze Torc", "stats": {"strength": 1}},
            {"name": "Silver Cord", "stats": {"dexterity": 1}},
            {"name": "Stone Amulet", "stats": {"constitution": 1}},
            {"name": "Crystal Pendant", "stats": {"intelligence": 1}},
            {"name": "Bone Medallion", "stats": {"wisdom": 1}},
            {"name": "Golden Chain", "stats": {"charisma": 1}}
        ],
        "rings": [
            # 20 Common rings - 1 buff each
            {"name": "Iron Band", "stats": {"strength": 1}},
            {"name": "Copper Ring", "stats": {"dexterity": 1}},
            {"name": "Brass Ring", "stats": {"constitution": 1}},
            {"name": "Silver Ring", "stats": {"intelligence": 1}},
            {"name": "Stone Ring", "stats": {"wisdom": 1}},
            {"name": "Wooden Ring", "stats": {"charisma": 1}},
            {"name": "Health Band", "stats": {"max_hp": 3}},
            {"name": "Might Ring", "stats": {"strength": 1}},
            {"name": "Swift Band", "stats": {"dexterity": 1}},
            {"name": "Hardy Ring", "stats": {"constitution": 1}},
            {"name": "Smart Band", "stats": {"intelligence": 1}},
            {"name": "Wise Ring", "stats": {"wisdom": 1}},
            {"name": "Charm Band", "stats": {"charisma": 1}},
            {"name": "Vigor Ring", "stats": {"max_hp": 5}},
            {"name": "Power Band", "stats": {"strength": 1}},
            {"name": "Grace Ring", "stats": {"dexterity": 1}},
            {"name": "Endure Band", "stats": {"constitution": 1}},
            {"name": "Mind Ring", "stats": {"intelligence": 1}},
            {"name": "Spirit Band", "stats": {"wisdom": 1}},
            {"name": "Soul Ring", "stats": {"charisma": 1}}
        ]
    },
    "Uncommon": {
        "necklaces": [
            # 20 Uncommon necklaces - 1 better buff each
            {"name": "Quality Chain", "stats": {"strength": 2}},
            {"name": "Fine Leather Cord", "stats": {"dexterity": 2}},
            {"name": "Steel Pendant", "stats": {"constitution": 2}},
            {"name": "Enchanted Amulet", "stats": {"intelligence": 2}},
            {"name": "Sacred Symbol", "stats": {"wisdom": 2}},
            {"name": "Elegant Necklace", "stats": {"charisma": 2}},
            {"name": "Greater Health Charm", "stats": {"max_hp": 8}},
            {"name": "Champion's Torc", "stats": {"strength": 2}},
            {"name": "Ranger's Chain", "stats": {"dexterity": 2}},
            {"name": "Sturdy Amulet", "stats": {"constitution": 2}},
            {"name": "Sage's Pendant", "stats": {"intelligence": 2}},
            {"name": "Elder's Medallion", "stats": {"wisdom": 2}},
            {"name": "Noble's Chain", "stats": {"charisma": 2}},
            {"name": "Superior Vitality Charm", "stats": {"max_hp": 12}},
            {"name": "Refined Torc", "stats": {"strength": 2}},
            {"name": "Polished Cord", "stats": {"dexterity": 2}},
            {"name": "Fortified Amulet", "stats": {"constitution": 2}},
            {"name": "Brilliant Pendant", "stats": {"intelligence": 2}},
            {"name": "Blessed Medallion", "stats": {"wisdom": 2}},
            {"name": "Radiant Chain", "stats": {"charisma": 2}}
        ],
        "rings": [
            # 20 Uncommon rings - 1 better buff each
            {"name": "Quality Band", "stats": {"strength": 2}},
            {"name": "Fine Ring", "stats": {"dexterity": 2}},
            {"name": "Steel Band", "stats": {"constitution": 2}},
            {"name": "Enchanted Ring", "stats": {"intelligence": 2}},
            {"name": "Sacred Band", "stats": {"wisdom": 2}},
            {"name": "Elegant Ring", "stats": {"charisma": 2}},
            {"name": "Greater Health Band", "stats": {"max_hp": 8}},
            {"name": "Champion's Ring", "stats": {"strength": 2}},
            {"name": "Ranger's Band", "stats": {"dexterity": 2}},
            {"name": "Sturdy Ring", "stats": {"constitution": 2}},
            {"name": "Sage's Band", "stats": {"intelligence": 2}},
            {"name": "Elder's Ring", "stats": {"wisdom": 2}},
            {"name": "Noble's Band", "stats": {"charisma": 2}},
            {"name": "Superior Vigor Ring", "stats": {"max_hp": 12}},
            {"name": "Refined Band", "stats": {"strength": 2}},
            {"name": "Polished Ring", "stats": {"dexterity": 2}},
            {"name": "Fortified Band", "stats": {"constitution": 2}},
            {"name": "Brilliant Ring", "stats": {"intelligence": 2}},
            {"name": "Blessed Band", "stats": {"wisdom": 2}},
            {"name": "Radiant Ring", "stats": {"charisma": 2}}
        ]
    },
    "Rare": {
        "necklaces": [
            # 20 Rare necklaces - 1 or 2 buffs each
            {"name": "Enchanted Chain", "stats": {"strength": 2, "constitution": 1}},
            {"name": "Shadow Pendant", "stats": {"dexterity": 2, "wisdom": 1}},
            {"name": "Crystal Amulet", "stats": {"intelligence": 2, "wisdom": 1}},
            {"name": "Golden Locket", "stats": {"charisma": 2, "intelligence": 1}},
            {"name": "Emerald Necklace", "stats": {"wisdom": 2, "constitution": 1}},
            {"name": "Ruby Choker", "stats": {"strength": 2, "charisma": 1}},
            {"name": "Lifeblood Chain", "stats": {"max_hp": 15}},
            {"name": "Berserker's Torc", "stats": {"strength": 3}},
            {"name": "Phantom Cord", "stats": {"dexterity": 2, "intelligence": 1}},
            {"name": "Ironheart Amulet", "stats": {"constitution": 3}},
            {"name": "Mindstone Pendant", "stats": {"intelligence": 3}},
            {"name": "Soulfire Medallion", "stats": {"wisdom": 3}},
            {"name": "Crown Jewel Chain", "stats": {"charisma": 3}},
            {"name": "Eternal Vigor Charm", "stats": {"constitution": 1, "max_hp": 10}},
            {"name": "Warlord's Torc", "stats": {"strength": 2, "dexterity": 1}},
            {"name": "Ghostwalker Cord", "stats": {"dexterity": 3}},
            {"name": "Stoneskin Amulet", "stats": {"constitution": 2, "strength": 1}},
            {"name": "Arcane Focus Pendant", "stats": {"intelligence": 2, "charisma": 1}},
            {"name": "Prophet's Medallion", "stats": {"wisdom": 2, "intelligence": 1}},
            {"name": "Sovereign Chain", "stats": {"charisma": 2, "wisdom": 1}}
        ],
        "rings": [
            # 20 Rare rings - 1 or 2 buffs each
            {"name": "Ring of Power", "stats": {"strength": 2}},
            {"name": "Ring of Grace", "stats": {"dexterity": 2}},
            {"name": "Ring of Vitality", "stats": {"constitution": 2}},
            {"name": "Ring of Intellect", "stats": {"intelligence": 2}},
            {"name": "Ring of Insight", "stats": {"wisdom": 2}},
            {"name": "Ring of Charm", "stats": {"charisma": 2}},
            {"name": "Ring of Life", "stats": {"max_hp": 15}},
            {"name": "Berserker's Band", "stats": {"strength": 3}},
            {"name": "Phantom Ring", "stats": {"dexterity": 2, "intelligence": 1}},
            {"name": "Ironheart Band", "stats": {"constitution": 3}},
            {"name": "Mindstone Ring", "stats": {"intelligence": 3}},
            {"name": "Soulfire Band", "stats": {"wisdom": 3}},
            {"name": "Crown Ring", "stats": {"charisma": 3}},
            {"name": "Eternal Vigor Band", "stats": {"constitution": 1, "max_hp": 10}},
            {"name": "Warlord's Ring", "stats": {"strength": 2, "dexterity": 1}},
            {"name": "Ghostwalker Band", "stats": {"dexterity": 3}},
            {"name": "Stoneskin Ring", "stats": {"constitution": 2, "strength": 1}},
            {"name": "Arcane Focus Band", "stats": {"intelligence": 2, "charisma": 1}},
            {"name": "Prophet's Ring", "stats": {"wisdom": 2, "intelligence": 1}},
            {"name": "Sovereign Band", "stats": {"charisma": 2, "wisdom": 1}}
        ]
    },
    "Epic": {
        "necklaces": [
            # 20 Epic necklaces - 1 or 2 better buffs each
            {"name": "Dragonfire Chain", "stats": {"strength": 3, "constitution": 2}},
            {"name": "Voidwalker Pendant", "stats": {"dexterity": 4}},
            {"name": "Aegis Amulet", "stats": {"constitution": 3, "max_hp": 15}},
            {"name": "Astral Locket", "stats": {"intelligence": 3, "wisdom": 2}},
            {"name": "Divine Necklace", "stats": {"wisdom": 4}},
            {"name": "Empress Choker", "stats": {"charisma": 3, "intelligence": 2}},
            {"name": "Immortal Life Chain", "stats": {"max_hp": 25}},
            {"name": "Titan's Torc", "stats": {"strength": 4}},
            {"name": "Shadowmaster Cord", "stats": {"dexterity": 3, "wisdom": 2}},
            {"name": "Adamant Amulet", "stats": {"constitution": 4}},
            {"name": "Archmage Pendant", "stats": {"intelligence": 4}},
            {"name": "Oracle's Medallion", "stats": {"wisdom": 3, "intelligence": 2}},
            {"name": "Imperial Chain", "stats": {"charisma": 4}},
            {"name": "Lifeguard Charm", "stats": {"constitution": 2, "max_hp": 20}},
            {"name": "Champion's Torc", "stats": {"strength": 3, "charisma": 1}},
            {"name": "Stormwind Cord", "stats": {"dexterity": 3, "constitution": 1}},
            {"name": "Fortress Amulet", "stats": {"constitution": 3, "strength": 2}},
            {"name": "Cosmic Pendant", "stats": {"intelligence": 3, "charisma": 2}},
            {"name": "Transcendent Medallion", "stats": {"wisdom": 3, "charisma": 1}},
            {"name": "Sovereign Chain", "stats": {"charisma": 3, "strength": 1}}
        ],
        "rings": [
            # 20 Epic rings - 1 or 2 better buffs each
            {"name": "Dragonfire Band", "stats": {"strength": 3, "constitution": 2}},
            {"name": "Voidwalker Ring", "stats": {"dexterity": 4}},
            {"name": "Aegis Band", "stats": {"constitution": 3, "max_hp": 15}},
            {"name": "Astral Ring", "stats": {"intelligence": 3, "wisdom": 2}},
            {"name": "Divine Band", "stats": {"wisdom": 4}},
            {"name": "Empress Ring", "stats": {"charisma": 3, "intelligence": 2}},
            {"name": "Immortal Life Band", "stats": {"max_hp": 25}},
            {"name": "Titan's Ring", "stats": {"strength": 4}},
            {"name": "Shadowmaster Band", "stats": {"dexterity": 3, "wisdom": 2}},
            {"name": "Adamant Ring", "stats": {"constitution": 4}},
            {"name": "Archmage Band", "stats": {"intelligence": 4}},
            {"name": "Oracle's Ring", "stats": {"wisdom": 3, "intelligence": 2}},
            {"name": "Imperial Band", "stats": {"charisma": 4}},
            {"name": "Lifeguard Ring", "stats": {"constitution": 2, "max_hp": 20}},
            {"name": "Champion's Band", "stats": {"strength": 3, "charisma": 1}},
            {"name": "Stormwind Ring", "stats": {"dexterity": 3, "constitution": 1}},
            {"name": "Fortress Band", "stats": {"constitution": 3, "strength": 2}},
            {"name": "Cosmic Ring", "stats": {"intelligence": 3, "charisma": 2}},
            {"name": "Transcendent Band", "stats": {"wisdom": 3, "charisma": 1}},
            {"name": "Sovereign Ring", "stats": {"charisma": 3, "strength": 1}}
        ]
    },
    "Legendary": {
        "necklaces": [
            # 10 Legendary necklaces - 2 or 3 buffs each
            {"name": "Ancient Dragon Chain", "stats": {"strength": 4, "constitution": 3, "max_hp": 20}},
            {"name": "Shadowlord's Pendant", "stats": {"dexterity": 4, "wisdom": 3}},
            {"name": "Titan's Amulet", "stats": {"constitution": 5, "strength": 2}},
            {"name": "Starweaver Locket", "stats": {"intelligence": 4, "wisdom": 3, "charisma": 2}},
            {"name": "Celestial Guardian Chain", "stats": {"wisdom": 4, "constitution": 3}},
            {"name": "Divine Emperor Choker", "stats": {"charisma": 4, "intelligence": 3, "strength": 2}},
            {"name": "Immortal's Embrace Chain", "stats": {"max_hp": 30, "constitution": 3}},
            {"name": "Worldbreaker Pendant", "stats": {"strength": 5, "dexterity": 2}},
            {"name": "Voidmaster's Amulet", "stats": {"dexterity": 4, "intelligence": 3, "wisdom": 2}},
            {"name": "Phoenix Heart Chain", "stats": {"constitution": 4, "wisdom": 3, "max_hp": 25}}
        ],
        "rings": [
            # 10 Legendary rings - 2 or 3 buffs each
            {"name": "Ring of the Titan", "stats": {"strength": 3, "constitution": 1}},
            {"name": "Ring of the Shadow", "stats": {"dexterity": 3, "wisdom": 1}},
            {"name": "Ring of the Archmage", "stats": {"intelligence": 3, "charisma": 1}},
            {"name": "Ring of the Oracle", "stats": {"wisdom": 3, "intelligence": 1}},
            {"name": "Ancient Dragon Band", "stats": {"strength": 4, "constitution": 3, "max_hp": 20}},
            {"name": "Shadowlord's Ring", "stats": {"dexterity": 4, "wisdom": 3}},
            {"name": "Titan's Band", "stats": {"constitution": 5, "strength": 2}},
            {"name": "Starweaver Ring", "stats": {"intelligence": 4, "wisdom": 3, "charisma": 2}},
            {"name": "Celestial Guardian Band", "stats": {"wisdom": 4, "constitution": 3}},
            {"name": "Divine Emperor Ring", "stats": {"charisma": 4, "intelligence": 3, "strength": 2}}
        ]
    },
    "Mythic": {
        "necklaces": [
            # 5 Mythic necklaces - 5 or 6 buffs each
            {"name": "Chain of Absolute Power", "stats": {"strength": 6, "constitution": 5, "dexterity": 4, "charisma": 3, "max_hp": 40}},
            {"name": "Cosmic Transcendence Pendant", "stats": {"intelligence": 6, "wisdom": 5, "charisma": 4, "constitution": 3, "max_hp": 35}},
            {"name": "Reality Shaper's Amulet", "stats": {"strength": 5, "dexterity": 5, "constitution": 4, "intelligence": 3, "wisdom": 3, "max_hp": 30}},
            {"name": "Divine Avatar Chain", "stats": {"wisdom": 6, "charisma": 5, "intelligence": 4, "constitution": 4, "max_hp": 35}},
            {"name": "Omnipotent Guardian Pendant", "stats": {"constitution": 6, "strength": 5, "wisdom": 4, "dexterity": 3, "charisma": 3, "max_hp": 45}}
        ],
        "rings": [
            # 5 Mythic rings - 5 or 6 buffs each  
            {"name": "Ring of Ultimate Might", "stats": {"strength": 4, "constitution": 2}},
            {"name": "Ring of Perfect Balance", "stats": {"dexterity": 2, "intelligence": 2, "wisdom": 2}},
            {"name": "Ring of Divine Essence", "stats": {"charisma": 4, "wisdom": 2}},
            {"name": "Band of Absolute Power", "stats": {"strength": 6, "constitution": 5, "dexterity": 4, "charisma": 3, "max_hp": 40}},
            {"name": "Cosmic Transcendence Ring", "stats": {"intelligence": 6, "wisdom": 5, "charisma": 4, "constitution": 3, "dexterity": 3, "max_hp": 35}}
        ]
    }
}

# Racial stat bonuses and special abilities
RACIAL_BONUSES = {
    "Aasimar": {"str": 1, "dex": 0, "con": 1, "int": 0, "wis": 3, "cha": 3, "ability": "Radiant Strike: Heal self or ally 1d6 HP after a kill (once per battle)"},
    "Dragonborn": {"str": 3, "dex": 0, "con": 2, "int": -1, "wis": 0, "cha": 2, "ability": "Draconic Breath: Deal 1d6 damage to all enemies (once per battle)"},
    "Dwarf": {"str": 2, "dex": -1, "con": 4, "int": 0, "wis": 1, "cha": -2, "ability": "Stone's Endurance: Reduce incoming damage by 1d6 (once per battle)"},
    "Elf": {"str": 0, "dex": 3, "con": -1, "int": 2, "wis": 1, "cha": 1, "ability": "Precision Shot: Add +2 to an attack roll (once per battle)"},
    "Gnome": {"str": -2, "dex": 1, "con": -4, "int": 1, "wis": 4, "cha": 3, "ability": "Nimble Reflex: Force enemy attack –2 (once per battle)"},
    "Goliath": {"str": 4, "dex": 0, "con": 3, "int": -2, "wis": -2, "cha": -3, "ability": "Mighty Blow: +2 melee damage (once per battle)"},
    "Halfling": {"str": -2, "dex": 4, "con": 0, "int": 1, "wis": 0, "cha": 2, "ability": "Quick Jab: Bonus attack at half damage (once per battle)"},
    "Half-Elf": {"str": 0, "dex": 2, "con": 1, "int": 0, "wis": 0, "cha": 3, "ability": "Battle Harmony: You + ally gain +1 to hit until next turn (once per battle)"},
    "Half-Orc": {"str": 3, "dex": 0, "con": 2, "int": -2, "wis": 0, "cha": -1, "ability": "Rageborn: Drop to 1 HP instead of 0 & double damage for 1 turn (once per battle)"},
    "Human": {"str": 1, "dex": 1, "con": 1, "int": 1, "wis": 1, "cha": 1, "ability": "Adaptable Fighter: +1 to any attack or damage roll (once per battle)"},
    "Orc": {"str": 3, "dex": 0, "con": 2, "int": -3, "wis": 0, "cha": -2, "ability": "Savage Rage: At 1 HP, +3 damage next attack (once per battle)"},
    "Tiefling": {"str": -1, "dex": 2, "con": 1, "int": 1, "wis": 3, "cha": -2, "ability": "Infernal Wrath: After being hit, +2 to next attack roll (once per battle)"},
    "Aarakocra": {"str": 0, "dex": 4, "con": -1, "int": 0, "wis": 1, "cha": 0, "ability": "Dive Attack: +2 melee damage (once per battle)"},
    "Astral Elf": {"str": 0, "dex": 2, "con": 0, "int": 3, "wis": 2, "cha": -1, "ability": "Starlight Strike: +2 to a spell attack roll (once per battle)"},
    "Autognome": {"str": 0, "dex": -1, "con": 4, "int": 2, "wis": 0, "cha": -3, "ability": "Overclock: +1 damage to all attacks this turn (once per battle)"},
    "Bugbear": {"str": 3, "dex": 1, "con": 2, "int": -2, "wis": 0, "cha": -2, "ability": "Ambush Smash: +3 damage on first attack (once per battle)"},
    "Centaur": {"str": 2, "dex": 1, "con": 2, "int": -1, "wis": 0, "cha": 0, "ability": "Charging Strike: +2 melee damage (once per battle)"},
    "Changeling": {"str": -1, "dex": 2, "con": -1, "int": 0, "wis": 0, "cha": 4, "ability": "Deceptive Strike: +2 to hit next attack (once per battle)"},
    "Deep Gnome": {"str": -2, "dex": 2, "con": 1, "int": 1, "wis": 3, "cha": -2, "ability": "Stone Strike: +2 melee damage (once per battle)"},
    "Dhampir": {"str": 2, "dex": 2, "con": 0, "int": 0, "wis": -1, "cha": 1, "ability": "Vampiric Bite: Deal 1d6 damage & heal half (once per battle)"},
    "Duergar": {"str": 2, "dex": -1, "con": 3, "int": 0, "wis": 1, "cha": -2, "ability": "Enlarge Attack: +3 damage on next hit (once per battle)"},
    "Eladrin": {"str": 0, "dex": 2, "con": 0, "int": 2, "wis": 1, "cha": 2, "ability": "Season Strike: +2 damage or +2 healing (once per battle)"},
    "Fairy": {"str": -4, "dex": 5, "con": -5, "int": 4, "wis": -2, "cha": 3, "ability": "Fairy Blessing: Heal 2 allies 1d4 HP each (once per battle)"},
    "Firbolg": {"str": 2, "dex": 0, "con": 1, "int": 0, "wis": 3, "cha": -1, "ability": "Earth Smash: +2 melee damage (once per battle)"},
    "Genasi": {"str": 1, "dex": 1, "con": 2, "int": 1, "wis": 0, "cha": 0, "ability": "Elemental Surge: +1d4 elemental damage (once per battle)"},
    "Giff": {"str": 3, "dex": -1, "con": 2, "int": 0, "wis": 0, "cha": 1, "ability": "Gunpowder Burst: +3 ranged damage (once per battle)"},
    "Githyanki": {"str": 2, "dex": 1, "con": 0, "int": 2, "wis": -1, "cha": 0, "ability": "Psionic Slash: +1d4 psychic damage (once per battle)"},
    "Githzerai": {"str": 0, "dex": 1, "con": 0, "int": 2, "wis": 3, "cha": -2, "ability": "Mind Push: Enemy attack –2 (once per battle)"},
    "Goblin": {"str": -2, "dex": 3, "con": 0, "int": 0, "wis": 1, "cha": -1, "ability": "Sneaky Strike: +2 damage (once per battle)"},
    "Hadozee": {"str": 0, "dex": 2, "con": 1, "int": 0, "wis": 1, "cha": -1, "ability": "Combat Flip: +2 AC until next turn (once per battle)"},
    "Harengon": {"str": 0, "dex": 3, "con": 0, "int": 0, "wis": 2, "cha": 0, "ability": "Rabbit Strike: +2 melee damage (once per battle)"},
    "Hexblood": {"str": 0, "dex": 0, "con": 1, "int": 2, "wis": 2, "cha": -1, "ability": "Cursed Strike: +1d4 extra damage (once per battle)"},
    "Hobgoblin": {"str": 2, "dex": 1, "con": 2, "int": 0, "wis": 0, "cha": -2, "ability": "War Tactics: You + ally deal +1 damage this turn (once per battle)"},
    "Kalashtar": {"str": -1, "dex": 0, "con": 0, "int": 2, "wis": 3, "cha": 1, "ability": "Psychic Strike: +1d4 psychic damage (once per battle)"},
    "Kender": {"str": -1, "dex": 2, "con": 0, "int": 0, "wis": 1, "cha": 2, "ability": "Taunting Blow: Enemy hit suffers –2 to next attack roll (once per battle)"},
    "Kenku": {"str": -2, "dex": 3, "con": -1, "int": 2, "wis": 1, "cha": 0, "ability": "Echo Strike: +2 to hit next attack (once per battle)"},
    "Kobold": {"str": -3, "dex": 2, "con": -2, "int": 0, "wis": 0, "cha": 2, "ability": "Pack Strike: +2 damage if ally also attacked target (once per battle)"},
    "Leonin": {"str": 3, "dex": 2, "con": 2, "int": -1, "wis": 0, "cha": -2, "ability": "Ferocious Roar: +2 damage to all your attacks this turn (once per battle)"},
    "Lizardfolk": {"str": 2, "dex": 1, "con": 2, "int": -1, "wis": 0, "cha": -2, "ability": "Hungry Jaws: Deal 1d4 damage & heal 1 HP (once per battle)"},
    "Loxodon": {"str": 3, "dex": -2, "con": 3, "int": 0, "wis": 1, "cha": -1, "ability": "Trunk Slam: +3 melee damage (once per battle)"},
    "Minotaur": {"str": 4, "dex": 0, "con": 2, "int": -2, "wis": 0, "cha": -2, "ability": "Goring Attack: +1d6 melee damage (once per battle)"},
    "Owlin": {"str": -2, "dex": 4, "con": 0, "int": 0, "wis": 2, "cha": 0, "ability": "Silent Strike: +2 ranged damage (once per battle)"},
    "Plasmoid": {"str": 0, "dex": 0, "con": 3, "int": 2, "wis": 0, "cha": -2, "ability": "Acid Slam: +1d4 acid damage (once per battle)"},
    "Reborn": {"str": 0, "dex": 0, "con": 2, "int": 2, "wis": 1, "cha": -2, "ability": "Undead Vigor: Heal 1d6 HP on your next hit (once per battle)"},
    "Satyr": {"str": -1, "dex": 2, "con": 0, "int": 0, "wis": 0, "cha": 4, "ability": "Wild Strike: +2 to hit (once per battle)"},
    "Sea Elf": {"str": 1, "dex": 2, "con": 1, "int": 0, "wis": 1, "cha": 0, "ability": "Tide Strike: +1d4 damage (once per battle)"},
    "Shadar-kai": {"str": 0, "dex": 2, "con": 1, "int": 0, "wis": 2, "cha": -1, "ability": "Shadow Slash: +2 damage (once per battle)"},
    "Shifter": {"str": 2, "dex": 1, "con": 2, "int": -1, "wis": 0, "cha": 0, "ability": "Shifted Strike: +2 to hit (once per battle)"},
    "Simic Hybrid": {"str": 1, "dex": 1, "con": 2, "int": 2, "wis": 0, "cha": -2, "ability": "Mutant Attack: +1d4 extra damage (once per battle)"},
    "Tabaxi": {"str": 0, "dex": 4, "con": -1, "int": 0, "wis": 1, "cha": 1, "ability": "Pouncing Strike: +2 melee damage (once per battle)"},
    "Thri-kreen": {"str": 2, "dex": 2, "con": 1, "int": 0, "wis": 0, "cha": -3, "ability": "Multi-Blow: Make 2 strikes at half damage (once per battle)"},
    "Tortle": {"str": 2, "dex": -2, "con": 3, "int": 0, "wis": 1, "cha": 0, "ability": "Shell Guard: Reduce next damage by 1d6 (once per battle)"},
    "Triton": {"str": 2, "dex": 0, "con": 2, "int": 0, "wis": 1, "cha": 0, "ability": "Ocean Strike: +2 damage (once per battle)"},
    "Vedalken": {"str": -1, "dex": 0, "con": 1, "int": 3, "wis": 2, "cha": -1, "ability": "Mind Surge: +2 spell damage (once per battle)"},
    "Verdan": {"str": -1, "dex": 2, "con": 0, "int": 0, "wis": 1, "cha": 2, "ability": "Adaptive Blow: +1d4 damage (once per battle)"},
    "Warforged": {"str": 2, "dex": 0, "con": 3, "int": 0, "wis": 0, "cha": -2, "ability": "Steel Slam: +2 damage & resist 1 damage (once per battle)"},
    "Yuan-ti": {"str": 0, "dex": 1, "con": 1, "int": 2, "wis": 2, "cha": 0, "ability": "Venom Strike: +1d4 poison damage (once per battle)"}
}

# Class stat bonuses (no special abilities - stats only)
CLASS_BONUSES = {
    "Artificer": {"str": -2, "dex": 1, "con": 0, "int": 5, "wis": 1, "cha": -1},
    "Barbarian": {"str": 5, "dex": 2, "con": 3, "int": -5, "wis": -3, "cha": -2},
    "Bard": {"str": -1, "dex": 1, "con": -1, "int": 1, "wis": -2, "cha": 5},
    "Cleric": {"str": 0, "dex": 0, "con": 2, "int": -1, "wis": 5, "cha": 1},
    "Druid": {"str": -1, "dex": 1, "con": 0, "int": 2, "wis": 4, "cha": 0},
    "Fighter": {"str": 4, "dex": 2, "con": 3, "int": -2, "wis": -2, "cha": -2},
    "Monk": {"str": 0, "dex": 5, "con": 0, "int": 0, "wis": 3, "cha": -3},
    "Paladin": {"str": 3, "dex": 0, "con": 3, "int": -2, "wis": 1, "cha": 4},
    "Ranger": {"str": 1, "dex": 4, "con": 1, "int": 0, "wis": 3, "cha": -2},
    "Rogue": {"str": -1, "dex": 5, "con": -1, "int": 0, "wis": 2, "cha": -1},
    "Sorcerer": {"str": -2, "dex": 0, "con": 1, "int": 0, "wis": -1, "cha": 5},
    "Warlock": {"str": -1, "dex": 0, "con": 2, "int": 2, "wis": 0, "cha": 4},
    "Wizard": {"str": -3, "dex": -1, "con": 0, "int": 5, "wis": 2, "cha": -1}
}

# Weapon categories for stat bonuses
STRENGTH_WEAPONS = ["Club", "Great Club", "Great Sword", "Warhammer", "Battle Axe", "Great Axe", "Maul", 
                    "Pike", "Quarterstaff", "Mace", "Halberd", "Glaive", "Light Hammer", "Hand Axe", 
                    "Morningstar", "Trident", "War Pick", "Sickle", "Flail", "Lance"]
DEXTERITY_WEAPONS = ["Dagger", "Short Sword", "Rapier", "Scimitar", "Whip", "Hand Crossbow", "Crossbow", 
                     "Short Bow", "Long Bow", "Dart", "Blowgun", "Slingshot"]

# Versatile weapons can use either Str or Dex (player's choice)
VERSATILE_WEAPONS = ["Long Sword", "Spear", "Javelin"]

def get_weapon_stat_display(weapon_name: str) -> str:
    """Get the stat requirement display for a weapon."""
    if weapon_name in STRENGTH_WEAPONS:
        return "(Str)"
    elif weapon_name in DEXTERITY_WEAPONS:
        return "(Dex)"
    elif weapon_name in VERSATILE_WEAPONS:
        return "(Str/Dex)"
    else:
        return "(Str)"  # Default to Strength if not categorized

def get_spell_stat_display(attack_name: str, character_class: str = None) -> str:
    """Get the stat requirement display for a spell/attack based on class and attack type."""
    attack_lower = attack_name.lower()
    
    # Healing spells use Wisdom for most classes
    if any(word in attack_lower for word in ['heal', 'blessing', 'mercy', 'soothing', 'cure', 'restoration', 'regeneration']):
        if character_class == 'Cleric':
            return "(Wis)"
        elif character_class == 'Druid':
            return "(Wis)"
        elif character_class == 'Paladin':
            return "(Wis)"
        else:
            return "(Wis)"  # Default healing to Wisdom
    
    # Determine spell stat based on class
    if character_class == 'Wizard':
        return "(Int)"
    elif character_class == 'Sorcerer':
        return "(Cha)"
    elif character_class == 'Warlock':
        return "(Cha)"
    elif character_class == 'Cleric':
        return "(Wis)"
    elif character_class == 'Druid':
        return "(Wis)"
    elif character_class == 'Paladin':
        return "(Cha)"
    elif character_class == 'Ranger':
        return "(Wis)"
    elif character_class == 'Bard':
        return "(Cha)"
    elif character_class == 'Artificer':
        return "(Int)"
    
    # For non-spell attacks (physical abilities), check if it's a spell-like ability
    if any(word in attack_lower for word in ['magic', 'spell', 'arcane', 'divine', 'eldritch', 'mystic', 'elemental', 'fire', 'ice', 'lightning', 'frost', 'flame', 'bolt', 'ray', 'blast']):
        # It's a magical attack, use class spellcasting stat
        if character_class == 'Wizard':
            return "(Int)"
        elif character_class in ['Sorcerer', 'Warlock', 'Bard', 'Paladin']:
            return "(Cha)"
        elif character_class in ['Cleric', 'Druid', 'Ranger']:
            return "(Wis)"
        else:
            return "(Int)"  # Default magical attacks to Intelligence
    
    # Physical abilities use Str or Dex
    if any(word in attack_lower for word in ['strike', 'swing', 'slam', 'smash', 'charge', 'crush', 'throw', 'grapple']):
        return "(Str)"
    elif any(word in attack_lower for word in ['shot', 'dart', 'arrow', 'bolt', 'pierce', 'stab', 'flicker']):
        return "(Dex)"
    
    # Default based on class for other abilities
    if character_class in ['Fighter', 'Barbarian', 'Paladin']:
        return "(Str)"
    elif character_class in ['Rogue', 'Ranger', 'Monk']:
        return "(Dex)"
    elif character_class == 'Wizard':
        return "(Int)"
    elif character_class in ['Sorcerer', 'Warlock', 'Bard']:
        return "(Cha)"
    elif character_class in ['Cleric', 'Druid']:
        return "(Wis)"
    else:
        return "(Str)"  # Default fallback

# Global attack pools (25 moves per class). We generate a 25-move pool for every class
# listed in CLASSES so each class has a consistent set to learn from.
# Full themed attack pools (25 moves per class). Each string is a human-readable
# move name with an approximate damage die in parentheses. These are used for
# starting moves and level-up choices.
ATTACK_POOLS = {
    'Fighter': [
        'Power Strike (1d8) - Strong melee attack using weapon + STR/DEX + weapon rarity bonus',
        'Shield Bash (1d6) - Strike with shield, deals damage + stuns briefly', 
        'Whirling Cleave (1d8) - Spinning attack that can hit multiple nearby enemies',
        'Battle Cry (buff) - Inspiring shout that boosts party morale and damage',
        'Sunder (1d6) - Targeted strike to break enemy armor and reduce their AC',
        'Heavy Overhead (1d10) - Devastating downward strike with maximum force',
        'Piercing Thrust (1d8) - Precise stabbing attack that ignores some armor',
        'Guarded Slash (1d6) - Careful attack while maintaining defensive posture',
        'Momentum Strike (1d8) - Follow-up attack that gains power from previous hits',
        'Shield Charge (1d6) - Rush forward with shield to knock down enemies',
        'Rapid Slash (1d6) - Quick series of light cuts for consistent damage',
        'Counter Thrust (1d6) - Defensive strike triggered by enemy attacks',
        'Iron Riposte (1d8) - Perfect counter-attack after successful block',
        'Crushing Blow (1d10) - Bone-shattering strike with chance to cripple',
        'Blade Flourish (1d6) - Skillful weapon display that intimidates foes',
        'Tactical Strike (1d8) - Calculated attack targeting enemy weak points',
        'Hooking Strike (1d6) - Curved strike that pulls enemies closer',
        'Sweeping Kick (1d4) - Low attack to trip enemies and knock them down',
        'Armor Break (1d6) - Focused strike to permanently damage enemy armor',
        'Focused Jab (1d6) - Precise thrust targeting vital points',
        'Defensive Stance (buff) - Combat position that increases AC and reduces damage',
        'Second Wind (heal) - Rally your strength to recover HP mid-battle',
        'Overpower (1d12) - Ultimate technique using all your combat training',
        'Precision Cut (1d8) - Surgical strike with increased critical hit chance',
        'Grapple Toss (1d6) - Grab and throw enemy for damage and positioning'
    ],
    'Barbarian': [
        'Reckless Swing (1d10) - Wild attack trading defense for massive damage potential',
        'Rending Slash (1d8) - Brutal cut that causes bleeding and ongoing damage',
        'Berserker Charge (1d10) - Frenzied rush that builds momentum with each step',
        'Skull Smash (1d12) - Devastating head strike that can instantly kill weaker foes',
        'Frenzy (multi) - Enter rage state for multiple attacks but lose some control',
        'Axe Cleave (1d10) - Mighty swing that cuts through multiple enemies in line',
        'Wild Swing (1d8) - Unpredictable attack with random damage variation',
        'Earthshaker (1d6) - Ground-pounding strike that knocks all nearby enemies down',
        'Rage Smash (1d12) - Channel pure fury into one overwhelming blow',
        'Savage Bite (1d8) - Primal attack using teeth and claws like a wild beast',
        'Chopping Blow (1d8) - Relentless hacking strikes that wear down armor',
        'Thunder Roar (debuff) - Intimidating bellow that weakens enemy resolve',
        'Crushing Pound (1d10) - Overhead slam that can shatter shields and bones',
        'Feral Lunge (1d8) - Beast-like pounce covering great distance instantly',
        'Bloodletting (1d6) - Vicious cuts designed to cause maximum bleeding',
        'Whirlwind (1d8) - Spinning rampage hitting everything within reach',
        'Savage Chop (1d10) - Merciless hacking that ignores enemy defenses',
        'Rending Cleave (1d12) - Ultimate cleaving strike that tears through anything',
        'Bear Hug (stun) - Crushing embrace that immobilizes and suffocates enemies',
        'Primal Howl (buff) - Ancient war cry that empowers your primal instincts',
        'Gore (1d8) - Horned headbutt or tusked charge for piercing damage',
        'Overrun (1d6) - Trample smaller enemies underfoot while advancing',
        'Grip and Rip (1d8) - Grab enemy limbs and tear them with raw strength',
        'Boulder Toss (1d6) - Hurl massive rocks or debris at distant targets',
        'Raging Finish (1d12) - Final berserker technique channeling all fury into one strike'
    ],
    'Rogue': [
        'Sneak Stab (1d8) - Silent strike from concealment targeting vital organs',
        'Quick Jab (1d6) - Fast dagger thrust aimed at vulnerable spots',
        'Caltrop Toss (trap) - Scatter spikes that damage and slow pursuing enemies',
        'Shadow Step (utility) - Teleport through darkness to reposition tactically',
        'Backstab (1d10) - Devastating attack from behind targeting spine or heart',
        'Poisoned Needle (1d6) - Tiny coated dart delivering concentrated toxins',
        'Eviscerate (1d8) - Brutal disemboweling strike with curved blade',
        'Disarm Trap (utility) - Safely disable mechanical hazards and recover components',
        'Feint (debuff) - Deceptive movement that leaves enemy open to attack',
        'Twin Daggers (1d6) - Synchronized dual strikes with both hands',
        'Silent Cut (1d6) - Noiseless throat slash for silent elimination',
        'Garrote (bleed) - Strangling wire that cuts deep and causes bleeding',
        'Ambush Strike (1d8) - Surprise attack from hidden position',
        'Slip Away (escape) - Nimble escape maneuver through tight spaces',
        'Precision Stab (1d8) - Carefully aimed thrust hitting weak points',
        'Trick Shot (1d6) - Ricocheted throwing knife that curves around cover',
        'Blade Dance (1d6) - Flowing combat style with spinning blade work',
        'Vanish (hide) - Become invisible using shadows and misdirection',
        'Flurry of Knives (1d6) - Rapid barrage of thrown blades',
        'Pressure Point (stun) - Precise strike that temporarily paralyzes enemy',
        'Throwing Knife (1d4) - Basic ranged attack with balanced blade',
        'Quick Hands (steal) - Sleight of hand to pilfer enemy items mid-combat',
        'Acrobatic Kick (1d4) - Athletic strike using momentum and flexibility',
        'Setup Shot (buff) - Prepare perfect angle for devastating follow-up attack',
        'Fatal Strike (1d12) - Professional assassination technique for instant kills'
    ],
    'Ranger': [
        'Aimed Shot (1d8) - Carefully targeted arrow using bowmanship training',
        'Twin Arrows (1d6) - Notch two arrows simultaneously for double strike',
        'Trap Set (utility) - Place concealed snares using wilderness survival skills',
        'Volley (1d6) - High arcing shot that rains arrows down on enemies',
        'Piercing Arrow (1d8) - Armor-penetrating shot using bodkin point arrows',
        'Snipe (1d10) - Long-distance precision shot from concealed position',
        'Tracking Shot (1d6) - Arrow that curves to follow moving targets',
        'Volley Rain (1d6) - Multiple arrows fired rapidly in wide spread pattern',
        'Poison Arrow (1d6) - Nature toxin-coated projectile causing ongoing damage',
        'Hunter’s Mark (buff) - Designate a target to deal extra damage',
        'Rapid Fire (1d6) - Quick succession of arrows using expert draw technique',
        'Concussive Shot (1d6) - Blunt arrow designed to stun rather than pierce',
        'Ricochet (1d6) - Angled shot that bounces off surfaces to hit behind cover',
        'Nature’s Bite (1d8) - Vicious strike empowered by the primal forces of nature',
        'Entrap (control) - Binding shot using rope or vine-attached arrows',
        'Longshot (1d10) - Maximum range shot requiring exceptional archery skill',
        'Eagle Eye (crit buff) - Enhanced vision that reveals enemy weak points',
        'Camouflage (hide) - Blend with natural environment to avoid detection',
        'Explosive Arrow (1d8) - Alchemical tip that detonates on impact for area damage',
        'Focused Volley (1d8) - Concentrated barrage targeting single enemy weak spot',
        'Pierce Armor (1d6) - Specialized technique for penetrating heavy protection',
        'Call Companion (summon) - Whistle to bring trained animal ally into battle',
        'Net Throw (entangle) - Weighted net that immobilizes multiple foes at once',
        'Trap Spike (trap) - Hidden punji stakes that wound enemies who step on them',
        'Fatal Arrow (1d12) - Perfect shot aimed at the heart for instant elimination'
    ],
    'Wizard': [
        'Arcane Bolt (1d10) - Pure magical energy projectile that pierces most defenses',
        'Frost Spark (1d6) - Small ice crystal that slows enemies on impact',
        'Fire Ray (1d8) - Concentrated beam of flames that ignites flammable materials',
        'Magic Missile (1d6) - Homing energy dart that never misses its target',
        'Chain Lightning (1d8) - Electric arc that jumps between multiple enemies',
        'Ice Shard (1d6) - Razor-sharp frozen projectile with piercing damage',
        'Mystic Shield (buff) - Invisible barrier that deflects physical attacks',
        'Arcane Explosion (1d6) - Radial burst of magical force affecting all nearby foes',
        'Mana Burst (1d8) - Release stored magical energy in devastating pulse',
        'Gravity Well (control) - Create area of intense gravitational pull',
        'Meteor Shard (1d10) - Summon burning rock fragment from the heavens',
        'Glyph Trap (trap) - Place magical rune that triggers when enemies approach',
        'Temporal Flicker (utility) - Brief time manipulation for tactical repositioning',
        'Elemental Surge (1d8) - Channel raw elemental forces through your staff',
        'Warding Ward (buff) - Protective enchantment that repels hostile magic',
        'Spectral Hand (1d6) - Ghostly appendage that strikes from distance',
        'Siphon Life (drain) - Dark magic that transfers enemy vitality to you',
        'Elemental Beam (1d8) - Focused ray combining fire, ice, and lightning',
        'Crystal Lance (1d8) - Conjured spear of crystallized magical energy',
        'Polymorph (control) - Transform enemy into harmless creature temporarily',
        'Blink (teleport) - Instantaneous transportation to nearby location',
        'Forbidden Flame (1d10) - Dangerous fire magic with unpredictable effects',
        'Stasis Field (control) - Temporal prison that freezes enemies in time',
        'Runic Blast (1d8) - Ancient symbols release their stored power',
        'Arcane Lance (1d12) - Ultimate magical spear that pierces all defenses'
    ],
    'Sorcerer': [
        'Chaos Bolt (1d10) - Unpredictable magical energy with random elemental effects',
        'Ember Spark (1d6) - Small flame burst that can spread to nearby targets',
        'Voltaic Surge (1d8) - Electric discharge from your innate magical power',
        'Wild Flare (1d10) - Uncontrolled magic surge with variable outcomes',
        'Mana Spike (1d8) - Sharp projection of crystallized raw magical energy',
        'Elemental Flicker (1d6) - Rapidly shifting between fire, ice, and lightning',
        'Bloodfire (1d8) - Crimson flames fueled by your life force for extra power',
        'Eldritch Wave (1d8) - Otherworldly energy wave that distorts reality',
        'Spell Echo (utility) - Duplicate your last magical effect automatically',
        'Arcane Burst (1d8) - Explosive release of concentrated magical power',
        'Surge Blast (1d10) - Overcharged spell that risks magical backlash',
        'Chromatic Bolt (1d8) - Multi-colored energy beam cycling through elements',
        'Twist of Fate (debuff) - Alter probability to curse enemy with misfortune',
        'Leyline Lash (1d8) - Channel power from magical energy lines in earth',
        'Pyre Shot (1d10) - Intense fireball that leaves burning ground behind',
        'Resonant Pulse (1d6) - Harmonic vibration that shatters objects and bones',
        'Searing Orb (1d8) - Floating sphere of intense heat that tracks enemies',
        'Aether Rip (1d8) - Tear in reality that damages with pure void energy',
        'Wildstorm (multi) - Chaotic magical tempest affecting entire battlefield',
        'Cinder Rain (1d6) - Shower of burning particles falling from above',
        'Volcanic Touch (1d10) - Direct contact that erupts with molten energy',
        'Mystic Flick (1d6) - Casual gesture that releases surprising magical force',
        'Power Siphon (drain) - Absorb enemy magical energy to strengthen yourself',
        'Flashpoint (1d8) - Instantaneous combustion at target location',
        'Starflare (1d12) - Channel cosmic power for devastating stellar explosion'
    ],
    'Warlock': [
        'Eldritch Blast (1d10) - Otherworldly energy beam channeled from patron entity',
        'Hex Slash (1d6) - Cursed blade strike that weakens enemy defenses',
        'Soul Spike (1d8) - Direct attack on enemy essence bypassing physical armor',
        'Pact Bolt (1d8) - Dark magic projectile powered by infernal contract',
        'Nightshade (1d6) - Poison energy that spreads through enemy bloodstream',
        'Abyssal Grasp (control) - Spectral tentacles emerge to restrain targets',
        'Curse Thrum (debuff) - Malevolent whispers that cloud enemy judgment',
        'Spectral Lash (1d6) - Ghostly whip that strikes from unexpected angles',
        'Dread Flame (1d8) - Unholy fire that burns both body and soul',
        'Fiendish Reach (1d8) - Extend supernatural influence to distant enemies',
        'Bind Soul (utility) - Temporarily tether enemy spirit to prevent escape',
        'Pact Burst (1d8) - Explosive release of accumulated patron power',
        'Witchfire (1d6) - Eerie flames that reveal hidden enemies and secrets',
        'Shadow Rift (1d8) - Tear reality to strike through dimensional barriers',
        'Ebon Wave (1d10) - Spreading darkness that corrupts everything it touches',
        'Corrupting Touch (1d6) - Direct contact that withers flesh and spirit',
        'Hexing Ray (1d8) - Focused curse beam causing lingering misfortune',
        'Siphon Doom (drain) - Draw enemy life force to replenish your own',
        'Fell Chains (control) - Supernatural bonds that restrict enemy movement',
        'Doomcall (debuff) - Invoke patron\'s attention to mark enemy for doom',
        'Eldritch Fury (1d10) - Channel patron\'s wrath in devastating assault',
        'Abyssal Orb (1d8) - Conjure sphere of pure otherworldly malice',
        'Cinder Curse (1d6) - Smoldering hex that causes ongoing burning pain',
        'Soulflame (1d8) - Ignite enemy spirit with fires from another realm',
        'Nightmare Bolt (1d12) - Ultimate patron gift manifesting deepest fears'
    ],
    'Cleric': [
        'Radiant Smite (1d8) - Holy weapon strike infused with divine light',
        'Mace of Faith (1d6) - Blessed blunt attack strengthened by devotion',
        'Divine Strike (1d8) - Channel deity\'s power through your weapon',
        'Sacred Bind (control) - Holy chains of light that restrain evil beings',
        'Healing Touch (heal) - Direct divine intervention to mend wounds',
        'Blessing Wave (buff) - Spread divine favor to strengthen allies',
        'Sanctified Ground (debuff) - Consecrate area to weaken unholy enemies',
        'Judgement (1d8) - Divine verdict that punishes the wicked',
        'Turn Undead (utility) - Holy presence that repels undead creatures',
        'Holy Lance (1d10) - Spear of pure divine energy piercing darkness',
        'Aura of Protection (buff) - Emanate divine shield protecting nearby allies',
        'Smite of Dawn (1d10) - Morning sun\'s power focused into devastating strike',
        'Mercy Bolt (1d6) - Gentle divine energy that heals allies or harms undead',
        'Consecrate (1d6) - Bless weapon or area with holy power',
        'Spirit Hammer (1d8) - Ethereal weapon that strikes incorporeal enemies',
        'Ward of Light (shield) - Barrier of radiant energy deflecting attacks',
        'Divine Beacon (heal) - Brilliant light that guides and heals the faithful',
        'Purifying Flame (1d8) - Holy fire that cleanses corruption and evil',
        'Harbinger (debuff) - Divine omen that fills enemies with dread',
        'Soothing Grace (heal) - Peaceful divine energy that calms and restores',
        'Zealous Strike (1d8) - Passionate blow driven by religious fervor',
        'Cleric’s Rebuke (1d6) - Divine retribution that punishes the wicked',
        'Penance (1d6) - Force enemy to feel weight of their misdeeds',
        'Sacred Shield (buff) - Divine protection that reduces incoming damage',
        'Embolden (buff) - Fill allies with divine courage and determination'
    ],
    'Druid': [
        'Thorn Whip (1d8) - Conjured vine covered in razor-sharp thorns for lashing',
        'Ember Seed (1d6) - Plant magical fire seeds that ignite on impact',
        'Bramble Burst (1d8) - Explosive growth of thorny vines from the ground',
        'Wild Growth (buff) - Accelerate natural healing and regeneration',
        'Nature’s Wrath (1d8) - Unleash the fury of the wilds upon foes',
        'Vine Snare (entangle) - Growing roots and vines that bind enemies in place',
        'Moonbolt (1d6) - Silvery beam of lunar energy piercing through darkness',
        'Feral Swipe (1d6) - Wild animal claw attack enhanced by primal instinct',
        'Stonecall (1d8) - Summon rocky projectiles from the earth itself',
        'Beastcall (summon) - Call upon animal allies to join the battle',
        'Rootbind (control) - Deep roots emerge to anchor enemies to the ground',
        'Healing Rain (heal) - Gentle precipitation that mends wounds naturally',
        'Windspike (1d6) - Compressed air blast sharp enough to pierce armor',
        'Fungal Spores (debuff) - Release toxic mushroom spores that weaken foes',
        'Sunbeam (1d8) - Focused ray of pure sunlight burning through enemies',
        'Lunar Lash (1d8) - Whip of concentrated moonlight with ethereal reach',
        'Sap Strength (buff) - Draw vitality from the earth to enhance power',
        'Camouflage Cloak (hide) - Blend seamlessly with natural surroundings',
        'Thicket Rush (1d6) - Charge through summoned undergrowth at enemies',
        'Elder Bark (shield) - Ancient tree skin protection against attacks',
        'Pollen Burst (1d6) - Explosive cloud of irritating plant matter',
        'Sprout Spike (1d4) - Tiny but sharp plant growth piercing from below',
        'Wild Surge (1d8) - Unpredictable burst of raw natural energy',
        'Nature’s Grasp (1d6) - Vines and roots surge forth at your command, seizing foes with the raw strength of the wild',
        'Ancient Roar (debuff) - Primordial bellow that intimidates all enemies'
    ],
    'Paladin': [
        'Divine Slash (1d8) - Holy blade strike blessed with righteous power',
        'Vow Strike (1d6) - Attack empowered by sacred oaths and promises',
        'Blessed Charge (1d8) - Righteous cavalry charge with divine momentum',
        'Judicator (1d10) - Powerful strike that judges enemies found wanting',
        'Aegis Bash (1d6) - Shield strike that protects while punishing foes',
        'Consecrated Ground (buff) - Bless battlefield to empower righteous forces',
        'Oathsworn Strike (1d8) - Attack fueled by unbreakable sacred vows',
        'Shield of Faith (buff) - Divine protection strengthening resolve and armor',
        'Smite of Vengeance (1d10) - Devastating blow against those who harm innocents',
        'Sanctified Blow (1d8) - Weapon strike blessed by divine authority',
        'Radiant Sweep (1d8) - Wide arc of holy light cutting through multiple foes',
        'Guardian Stand (buff) - Defensive stance protecting allies from harm',
        'Hammer of Resolve (1d10) - Crushing blow driven by unwavering determination',
        'Purging Strike (1d8) - Cleansing attack that burns away corruption',
        'Holy Judgement (1d12) - Ultimate divine verdict against evil beings',
        'Sacred Vigor (heal) - Divine energy that restores health and vitality',
        'Clemency (debuff) - Show mercy that weakens enemy aggression',
        'Luminous Lance (1d8) - Spear of brilliant light piercing through darkness',
        'Vigilant Guard (buff) - Watchful protection increasing defensive awareness',
        'Crusader’s Rush (1d8) - Swift charge fueled by holy zeal, striking with righteous force',
        'Mercy Strike (1d6) - Compassionate blow that spares while teaching lessons',
        'Oathbreaker Bane (1d8) - Special attack effective against those who break vows',
        'Seraphic Burst (1d10) - Angelic power exploding outward in divine radiance',
        'Empower (buff) - Fill allies with divine strength and courage',
        'Shieldslam (1d6) - Forceful shield bash that stuns and damages enemies'
    ],
    'Monk': [
        'Palm Strike (1d6) - Focused open-hand technique channeling inner energy',
        'Flurry (1d4) - Rapid series of precise strikes overwhelming defenses',
        'Staggering Blow (1d6) - Powerful strike that disrupts enemy balance',
        'Way of the Open Hand (utility) - Ancient technique for redirecting force',
        'Ki Burst (1d6) - Release stored life energy in concentrated attack',
        'Tiger Kick (1d6) - Fierce leg strike mimicking feline hunting prowess',
        'Lotus Palm (1d6) - Graceful strike that blooms with internal power',
        'Sweeping Leg (1d4) - Low kick designed to topple enemies to ground',
        'Meditative Heal (heal) - Inner focus that accelerates natural healing',
        'Evasion Roll (escape) - Fluid movement avoiding attacks while repositioning',
        'Pressure Point (stun) - Precise strike targeting nerve clusters for paralysis',
        'Rapid Palm (1d6) - Lightning-fast hand technique striking vital points',
        'Soaring Strike (1d8) - Leaping attack from above with devastating momentum',
        'Iron Body (buff) - Harden skin and muscles through ki manipulation',
        'Thunder Clap (1d6) - Sonic boom created by perfectly timed hand clap',
        'Spiral Pike (1d6) - Rotating strike that drills through enemy defenses',
        'Flying Kick (1d8) - Aerial technique combining momentum with precision',
        'Inner Focus (buff) - Deep meditation enhancing combat awareness',
        'Skyward Palm (1d6) - Upward strike channeling earth energy toward heavens',
        'Silent Step (hide) - Soundless movement masking your presence',
        'Chain Palm (multi) - Linked sequence of palm strikes building power',
        'Breath Control (heal) - Controlled breathing to center mind and heal body',
        'Monk’s Touch (1d4) - Gentle strike that channels healing energy',
        'Piercing Palm (1d6) - Focused strike that penetrates armor with ki energy',
        'Way of the Dragon (1d8) - Ultimate technique channeling draconic power'
    ],
    'Bard': [
        'Cutting Word (1d8) - Sharp verbal barb that wounds pride and body alike',
        'Songblade (1d6) - Musical weapon strike harmonized with magical melody',
        'Luthier’s Lure (debuff)','Inspiring Chorus (buff) - Uplifting song that motivates allies to greatness',
        'Dirge of Daring (buff) - Bold musical theme encouraging heroic action',
        'Silver Note (1d6) - Pure musical tone that resonates with magical power',
        'Ballad Strike (1d6) - Weapon attack synchronized with epic story-song',
        'Charming Tune (control) - Mesmerizing melody that bends enemy will',
        'Rhapsody (multi) - Complex musical piece weaving multiple magical effects',
        'Echoing Verse (1d6) - Repeating lyrical phrase that amplifies damage',
        'Staccato Shot (1d6) - Quick, sharp musical burst with piercing effect',
        'Melodic Swipe (1d6) - Graceful weapon arc following musical rhythm',
        'Muse’s Whim (utility) - Sudden burst of inspired magic, channeling unpredictable creativity for versatile effects',
        'Cacophony (debuff) - Discordant noise that disrupts enemy concentration',
        'Enthralling Ballad (charm) - Romantic song that captivates listeners',
        'Minstrel’s Strike (1d6) - Rhythmic blow infused with melodic cadence, turning song into a sharp physical strike',
        'Serenade (heal) - Soothing melody that mends wounds through harmony',
        'Quick Cadence (speed buff) - Fast-tempo rhythm that hastens movement',
        'Folk Tale (story-utility) - Share wisdom through traditional narrative',
        'Harmonic Blast (1d8) - Resonant frequency attack using sound waves',
        'Trickster’s Ditty (debuff) - Playful tune that confuses and misdirects foes',
        'Siren Call (control) - Irresistible song that compels enemies to approach',
        'Bardic Inspiration (buff) - Encourage allies with tales of heroic deeds',
        'Jester’s Jab (1d4) - Quick, comedic thrust that distracts and annoys',
        'Final Verse (1d8) - Climactic conclusion to epic musical performance'
    ],
    'Artificer': [
        'Thunder Gauntlet (1d8) - Mechanical fist enhanced with sonic boom generator',
        'Arc Pistol Shot (1d8) - Electrical discharge from precision-crafted weapon',
        'Wrench Bash (1d6) - Heavy tool repurposed as improvised bludgeoning weapon',
        'Tinker’s Trap (trap) - Mechanical device that ensnares and immobilizes foes',
        'Overclock (buff) - Push mechanical components beyond safe operating limits',
        'Clockwork Bite (1d6) - Mechanical jaw device that clamps onto enemies',
        'Steam Blast (1d8) - Pressurized vapor release causing burns and blindness',
        'Gyro Throw (1d6) - Spinning disc projectile with gyroscopic stability',
        'Mana Conduit (utility) - Channel magical energy through crafted apparatus',
        'Magnetic Lash (1d6) - Electromagnetic whip that attracts metal objects',
        'Bolt Volley (1d6) - Rapid-fire crossbow barrage using mechanical loader',
        'Gadget Spike (1d6) - Sharp projectile launched from wrist-mounted device',
        'Reclaim (heal) - Salvage useful components from battlefield debris',
        'Field Repair (heal) - Quick maintenance using portable tool kit',
        'Spark Grenade (1d8) - Explosive device creating electrical discharge',
        'Pulse Net (entangle) - Energy web that restrains enemies with electric bonds',
        'Arc Welder (1d8) - Industrial tool repurposed for combat welding attacks',
        'Servo Slam (1d8) - Mechanical actuator delivering crushing blow',
        'Flux Shield (buff) - Energy barrier generated by portable field generator',
        'Iron Grasp (stun) - Mechanical claw that grips and immobilizes foes',
        'Nano Swarm (1d6) - Microscopic robots that attack enemy systems',
        'Tinker’s Trick (utility) - Clever gadget that provides unexpected benefits',
        'Homing Cog (1d6) - Self-guiding gear that tracks and strikes targets',
        'Catalyst Burst (1d8) - Chemical reaction triggering explosive damage',
        'Prototype Strike (1d10) - Experimental weapon with unpredictable power'
    ]
}

def weapon_bonus_for(player: 'Character') -> int:
    """Return weapon damage bonus based on rarity base + level progression.
    Base damage: Common 1, Uncommon 3, Rare 5, Epic 7, Legendary 10, Mythic 15
    Level progression varies by rarity (random per level-up)
    """
    w = player.gear.get('Weapon')
    if not w:
        return 0
    
    # Base damage by rarity
    base_damages = {
        'Common': 1,
        'Uncommon': 3,
        'Rare': 5,
        'Epic': 7,
        'Legendary': 10,
        'Mythic': 15
    }
    base_damage = base_damages.get(w.rarity, 1)
    
    # Calculate level bonus from stored level progression
    # Each weapon should track its actual damage progression
    if hasattr(w, 'level_damage') and w.level_damage is not None:
        return w.level_damage
    else:
        # Fallback: calculate expected average for display
        level_bonus = calculate_average_level_bonus(w.rarity, w.level)
        return base_damage + level_bonus

def calculate_average_level_bonus(rarity: str, level: int) -> int:
    """Calculate expected average level bonus for weapon progression display."""
    if level <= 1:
        return 0
    
    # Average damage per level by rarity
    avg_per_level = {
        'Common': 1.0,     # +1 per level
        'Uncommon': 1.5,   # +1-2 per level (avg 1.5)
        'Rare': 2.0,       # +1-3 per level (avg 2.0)
        'Epic': 2.5,       # +2-3 per level (avg 2.5) 
        'Legendary': 3.0,  # +2-4 per level (avg 3.0)
        'Mythic': 6.0      # +6 per level
    }
    
    avg_bonus = avg_per_level.get(rarity, 1.0)
    return int((level - 1) * avg_bonus)

def get_weapon_special_abilities(player: 'Character') -> str:
    """Return a description of the weapon's special abilities based on rarity."""
    w = player.gear.get('Weapon')
    if not w:
        return "No weapon equipped."
    
    abilities = []
    
    if w.rarity == 'Legendary':
        abilities.append("* Heroic Strike: On natural 20 attack rolls, deals +1d8 + level/2 bonus damage")
    elif w.rarity == 'Mythic':
        abilities.append("* Mythic Power: +2 damage on every hit")
        abilities.append("* Devastating Strike: On natural 20 attack rolls, deals +1d12 + level bonus damage")
    
    if abilities:
        return f"{format_item(w.name, w.rarity)} Special Abilities:\n" + "\n".join(f"  {ability}" for ability in abilities)
    else:
        return f"{format_item(w.name, w.rarity)} has no special abilities."

def generate_weapon_damage(rarity: str, level: int) -> int:
    """Generate actual weapon damage with proper level progression."""
    # Base damage by rarity
    base_damages = {
        'Common': 1,
        'Uncommon': 3,
        'Rare': 5,
        'Epic': 7,
        'Legendary': 10,
        'Mythic': 15
    }
    
    base_damage = base_damages.get(rarity, 1)
    
    if level <= 1:
        return base_damage
    
    # Generate damage progression for each level
    total_damage = base_damage
    
    for current_level in range(2, level + 1):
        # Damage ranges per level by rarity
        if rarity == 'Common':
            damage_gain = 1  # Always +1
        elif rarity == 'Uncommon':
            damage_gain = random.randint(1, 2)  # +1-2
        elif rarity == 'Rare':
            damage_gain = random.randint(1, 3)  # +1-3
        elif rarity == 'Epic':
            damage_gain = random.randint(2, 3)  # +2-3
        elif rarity == 'Legendary':
            damage_gain = random.randint(2, 4)  # +2-4
        elif rarity == 'Mythic':
            damage_gain = 6  # Always +6
        else:
            damage_gain = 1
        
        total_damage += damage_gain
    
    return total_damage

def calculate_weapon_level_upgrade_cost(current_level: int, rarity: str) -> int:
    """Calculate gold cost for weapon level upgrade."""
    # Base cost: 200 gold + 25 per current level, modified by rarity
    base_cost = 200 + (current_level * 25)
    
    rarity_multipliers = {
        'Common': 1.0,
        'Uncommon': 1.5,
        'Rare': 2.0,
        'Epic': 3.0,
        'Legendary': 4.0,
        'Mythic': 6.0
    }
    
    multiplier = rarity_multipliers.get(rarity, 1.0)
    return int(base_cost * multiplier)

def armor_bonus_for(player: 'Character') -> int:
    """Return armor rating based on equipped armor rarity and level.
    Rarity: Common +1, Uncommon +2, Rare +3, Epic +4, Legendary +5, Mythic +6
    Level: +1 armor per 2 levels (levels 1-20 give +0 to +10 bonus)
    """
    a = player.gear.get('Armor')
    if not a:
        return 0
    
    # Rarity-based armor bonuses
    rarity_bonuses = {
        'Common': 1,
        'Uncommon': 2,
        'Rare': 3, 
        'Epic': 4,
        'Legendary': 5,
        'Mythic': 6
    }
    rarity_bonus = rarity_bonuses.get(a.rarity, 1)
    
    # Level-based armor bonus (+1 per 2 levels, max +10 at level 20)
    level_bonus = (a.level - 1) // 2
    
    return rarity_bonus + level_bonus

def class_default_die(player: 'Character') -> int:
    """Return a sensible default damage die for the player's class when an attack has no explicit NdM."""
    cls_die = {
        'Fighter':8,'Barbarian':10,'Rogue':8,'Ranger':8,'Wizard':6,'Sorcerer':8,'Warlock':8,'Cleric':8,'Druid':6,
        'Paladin':8,'Monk':6,'Bard':6,'Artificer':8,'Monk':6
    }
    return cls_die.get(player.cls, 6)

RARITIES = ["Common","Uncommon","Rare","Epic","Legendary","Mythic"]

FISH_POOL = {
    "Common":[
        "Mudscale Carp","Stonefin Trout","River Perch","Brook Minnow","Silt Catfish",
        "Marsh Biter","Puddle Picker","Gravel Goby","Silver Shad","Brackish Herring",
        "Cinder Minnow","Reed Rudd","Pond Carp","Silt Runner","Mire Chub",
        "Spotted Dace","Flathead Minnow","Gloom Carp","Peat Trout","Shoreling",
        "Grove Minnow","Clearfin","Dune Sardine","Crag Pike","Fenscale",
        "Willow Carp","Stoneback Perch","Rill Roach","Mossfin","Streamling",
        "Palefin","Barbed Sculpin","Riverling","Glint Carp","Boulder Trout",
        "Fogfin","Sprig Shiner","Shallow Snapper","Ochre Perch","Ridge Minnow",
    ],
    "Uncommon":[
        "Shimmer Bass","Bronze Perch","Dappled Trout","Sunset Minnow","Copper Scale",
        "Creek Jewel","Misty Carp","Ember Fin","Dewdrop Bass","Ripple Pike",
    ],
    "Rare":[
        "Celestial Minnow","Moonscale Pike","Glimmer Koi","Storm Eel",
        "Silvergill","Moonlit Char","Gale Carp","Flashback Trout","Thornjaw",
        "Glassfin","Nightscale","Dawn Pike","Ebon Carp","Silvercrest",
        "Skydarter","Lumin Trout","Azure Minnow","Frostback Eel","Mirror Koi",
        "Cloud Pike","Starling Snapper","Iridescent Carp","Torrent Pike","Sunpetal Minnow",
        "Void Eel","Moonbeam Char","Comet Shad","Seabright","Tempest Minnow",
    ],
    "Epic":[
        "Voidscale Leviathan","Starfire Salmon","Crystalfin Titan","Shadow Kraken Spawn",
        "Aurora Whale Fry","Nebula Koi","Timestorm Eel","Prism Bass","Cosmic Trout",
    ],
    "Legendary":[
        "Starwhale Fry","Abyssal Lanternfish","Sunscale Marlin","Celestial Leviathan Fry",
        "Eternal Koi","Aether Pike","Mythic Marefin","Oceanheart Carp","Primordial Eel","Skywhorl Trout",
    ]
}

GATHER_POOL = {
    "Common":[
        "Iron Shard","Copper Ore Chunk","Rat Pelt","Crude Leather Scraps","Wood Bundle",
        "Bone Chip","Old Cloth","Squirrel Fur","Coarse Thread","Pebble Ore",
        "Thin Leather","Herbal Stem","Brittle Bark","Sapling Twig","Clay Lump",
        "Moss Cluster","Dry Grass","Small Bone","Patch of Fur","Ashen Fragment",
        "Rusty Nail","Broken Cog","Torn Strap","Spindle Wood","Faded Petal",
        "Shallow Gem","Coal Pebble","Salt Crystal","Tiny Feather","Glass Sliver",
        "Rust Shred","Fragmented Ore","Lean Hide","Twig Bundle","Dried Root",
        "Flint Chip","Muddy Nugget","Soot Powder","Driftwood","Bramble Stem",
    ],
    "Uncommon":[
        "Brightstone Ore","Dewleaf","Solid Oak Bark","Refined Clay","Gleaming Pebble",
        "Woven Grass","Moonlit Moss","Ember Coal","Crystal Sand","Smooth Stone",
    ],
    "Rare":[
        "Glowcap Mushroom","Moonpetal Herb","Obsidian Fragment","Bloodthorn Herb","Silverleaf",
        "Nightshade Flower","Ironbloom","Singing Moss","Elder Bark","Star Fern",
        "Ghost Mushroom","Silversap","Void Lichen","Crimson Thorn","Echo Root",
        "Windflower","Deepcoal Nugget","Shimmerleaf","Frostbark","Glistening Resin",
        "Moonvine","Stormroot","Lotus Shard","Velvet Moss","Hidden Pearl",
        "Wisp Bloom","Bloodroot","Thunder Bloom","Silver Spore","Ironroot",
    ],
    "Epic":[
        "Voidcrystal Fragment","Starfall Essence","Chronobark","Planar Moss","Ethereal Bloom",
        "Dreamstone Ore","Celestial Sap","Infinity Petal","Astral Root","Nexus Spore",
    ],
    "Legendary":[
        "Dragonbloom","Phoenix Feather","Everbloom Petal","Soul Orchid","Ancient Myrrh",
        "Starwind Herb","Celestial Bark","Aurora Spores","Primordial Resin","Elderflower Core",
    ]
}

HUNT_POOL = {
    "Common":[
        "Boar Hide","Wolf Fang","Deer Meat","Rabbit Pelt",
        "Fox Pelt","Squirrel Tail","Hare Meat","Young Boar Tusk","Fawn Hide",
        "Otter Fur","Small Claw","Mole Hide","Pheasant Feather","Crow Talon",
        "Badger Pelt","Field Mouse","Stoat Fur","Grouse Meat","Young Wolf Tooth",
        "Young Stag Fur","Weasel Pelt","Hedgehog Quill","Ground Boar Rind","Rabbit Liver",
        "Doe Hide","Buck Antler Shard","Fisher Fur","Crane Feather","Pintail Pelt",
        "Marsh Fur","River Rat Hide","Burrow Hide","Cottontail Patch","Sparrow Feather",
    ],
    "Uncommon":[
        "Thick Boar Hide","Silver Fox Pelt","Keen Wolf Fang","Sturdy Antler Tip","Sharp Talon",
        "Pristine Feather","Dense Fur Patch","Polished Claw","Quality Hide","Bright Plume",
    ],
    "Rare":[
        "Tainted Wolf Hide","Dire Boar Tusk","Griffon Feather",
        "Wolfsbane Fang","Dire Claw","Stag Antler","Prowler Fur","Raven Crest",
        "Sable Pelt","Fen Drake Scale","Ridge Talon","Ghost Boar Tusk","Ironhide Patch",
        "Fen Feather","Duskwolf Pelt","Raptor Claw","Mire Stag Hide","Thunderhoof Shard",
        "Silverwing Feather","Howler Fang","Bracken Hide","Ebon Quill","Storm Drake Scale",
    ],
    "Epic":[
        "Shadowbeast Pelt","Voidwolf Fang","Titan Bear Hide","Starwing Feather","Primal Claw",
        "Ethereal Stag Antler","Phantom Fox Tail","Astral Prowler Fur","Nexus Drake Scale",
    ],
    "Legendary":[
        "Alpha Pelt","Ancient Antler","Heart of the Hunt","Celestial Feather","Elder Fang",
        "Kingscale","Moonstag Antler","Primeval Hide","Wyrm Claw","Oracle Plume",
    ]
}

ENEMY_MATS = {
    "Common":[
        "Goblin Ear Talisman","Bone Shard","Rusty Cog","Worn Cloth",
        "Torn Banner","Broken Dagger","Faded Coin","Cracked Lens","Splintered Gear",
        "Old Key","Mossy Token","Ragged Ribbon","Chicken Bone","Dull Spike",
        "Shale Fragment","Worn Boot Lace","Bent Nail","Dusty Relic","Empty Vial",
        "Rusted Shard","Tattered Cloth","Frayed Rope","Small Gem","Pale Talisman",
        "Polished Pebble","Shimmering Sliver","Warped Plate","Copper Trinket","Simple Charm",
        "Leather Strip","Broken Arrowhead","Torn Glove","Crude Ornament","Pebbled Shard",
        "Smudged Amulet","Plain Bead","Fallen Tooth","Small Horn","Worn Buckle",
        # Common jewelry
        "Simple Chain","Leather Cord","Iron Pendant","Copper Amulet","Wooden Symbol","Glass Bead Necklace",
        "Iron Band","Copper Ring","Brass Ring","Silver Ring","Stone Ring","Wooden Ring",
    ],
    "Uncommon":[
        "Polished Bone","Gleaming Coin","Sharp Metal Shard","Quality Cloth","Sturdy Cog",
        "Minor Rune Stone","Bright Gem Shard","Smooth Token","Clean Vial","Fine Thread",
    ],
    "Rare":[
        "Enchanted Sap","Ichor Vial","Soul Glass","Void Resin",
        "Runed Shard","Silver Filigree","Lesser Prism","Mana Thread","Elven Thread",
        "Mystic Sliver","Gilded Cog","Spirit Lantern","Arcane Dust","Elder Sigil",
        "Glowcore","Singing Shard","Moonsteel Scrap","Echo Crystal","Vial of Sparks",
        "Wisp Bottle","Ancient Token","Faded Rune","Sable Thread","Stormglass",
        "Luminous Chip","Sundered Plate","Bloodstone","Violet Shard","Whisper Shell",
        # Rare jewelry
        "Enchanted Chain","Shadow Pendant","Crystal Amulet","Golden Locket","Emerald Necklace","Ruby Choker",
        "Ring of Power","Ring of Grace","Ring of Vitality","Ring of Intellect","Ring of Insight","Ring of Charm",
    ],
    "Epic":[
        "Voidtouched Relic","Starcore Fragment","Planar Essence","Cosmic Filament","Ethereal Prism",
        "Temporal Shard","Reality Anchor","Dimensional Key","Astral Sigil","Nexus Crystal",
    ],
    "Legendary":[
        "Dragon Scale","Void Crystal","Prismatic Core","Phoenix Ash","Eternal Ember",
        "Abyssal Shard","Celestial Pearl","Starforged Chip","Primordial Seed","Divine Filament",
        # Legendary jewelry
        "Dragonheart Pendant","Mindstone Amulet","Starlight Chain","Phoenix Feather Necklace",
        "Ring of the Titan","Ring of the Shadow","Ring of the Archmage","Ring of the Oracle",
    ],
    "Mythic":[
        "Worldrender Blade","Voidcaller Staff","Genesis Hammer","Starfall Bow","Omnislayer Dagger",
        "Realitys Edge","Divine Executioner","Cosmic Ripper","Eternity Cleaver","Chaos Incarnate",
        # Mythic jewelry
        "Necklace of Eternal Power","Cosmic Mind Pendant","Ring of Ultimate Might",
        "Ring of Perfect Balance","Ring of Divine Essence",
    ]
}

# Default damage dice for enemies (used for display and actual enemy damage rolls)
ENEMY_DAMAGE = {
    'Cave Bat': '1d4',
    'Giant Rat': '1d4',
    'Bandit Cutpurse': '1d6',
    'Street Thug': '1d6',
    'Wild Dog': '1d6',
    'Bandit': '1d6',
    'Goblin Skirmisher': '1d6',
    'Goblin Scout': '1d6',
    'Wolf': '1d8',
    'Bandit Captain': '1d8',
    'Wolf Alpha': '1d10',
}

def enemy_damage_for(name: str, level: int) -> str:
    """Return a damage NdM string for the enemy name or a sensible fallback based on level.
    Regular enemies cap at 25 damage at level 20, bosses cap at 50 damage at level 20."""
    if name in ENEMY_DAMAGE:
        return ENEMY_DAMAGE[name]
    
    # Check if this is a boss (contains "Boss" or "Warden" in name)
    is_boss = "boss" in name.lower() or "warden" in name.lower()
    
    # fallback: scale die sides with level (level 1 -> d4, level2 -> d6, level3 -> d8, etc.)
    # But cap the damage at level 20: 25 for regular enemies, 50 for bosses
    if is_boss:
        # Boss damage scaling - cap at 50 damage (approximately 8d6 = 28 average, max 48)
        # At level 20, use 8d6+2 for 50 max damage
        if level >= 20:
            return "8d6+2"  # Max 50, average 30
        else:
            # Scale up to 8d6+2 at level 20
            dice_count = min(8, 1 + (level - 1) // 3)
            bonus = min(2, max(0, level - 17))
            if bonus > 0:
                return f"{dice_count}d6+{bonus}"
            else:
                return f"{dice_count}d6"
    else:
        # Regular enemy damage scaling - cap at 25 damage (approximately 4d6+1 = 15 average, max 25)
        if level >= 20:
            return "4d6+1"  # Max 25, average 15
        else:
            # Scale up to 4d6+1 at level 20
            dice_count = min(4, 1 + (level - 1) // 5)
            bonus = min(1, max(0, level - 19))
            if bonus > 0:
                return f"{dice_count}d6+{bonus}"
            else:
                return f"{dice_count}d6"

# ---- Upgrade Material Pools (Random Selection) ----
UPGRADE_MATERIAL_POOLS = {
    # Material pools by tier for random selection
    "Common": {
        "gather": ["Iron Shard", "Copper Ore Chunk", "Crude Leather Scraps", "Wood Bundle", "Bone Chip", "Old Cloth", "Coarse Thread", "Clay Lump"],
        "hunt": ["Boar Hide", "Wolf Fang", "Deer Meat", "Rabbit Pelt", "Fox Pelt", "Small Claw", "Pheasant Feather"],
        "enemy": ["Goblin Ear Talisman", "Bone Shard", "Rusty Cog", "Worn Cloth", "Broken Dagger", "Old Key"]
    },
    "Uncommon": {
        "gather": ["Brightstone Ore", "Dewleaf", "Solid Oak Bark", "Refined Clay", "Gleaming Pebble", "Ember Coal", "Crystal Sand"],
        "hunt": ["Thick Boar Hide", "Silver Fox Pelt", "Keen Wolf Fang", "Sturdy Antler Tip", "Sharp Talon", "Quality Hide"],
        "enemy": ["Polished Bone", "Gleaming Coin", "Sharp Metal Shard", "Quality Cloth", "Minor Rune Stone", "Bright Gem Shard"]
    },
    "Rare": {
        "gather": ["Glowcap Mushroom", "Moonpetal Herb", "Obsidian Fragment", "Bloodthorn Herb", "Silverleaf", "Nightshade Flower", "Elder Bark"],
        "hunt": ["Tainted Wolf Hide", "Dire Boar Tusk", "Griffon Feather", "Wolfsbane Fang", "Dire Claw", "Stag Antler"],
        "enemy": ["Enchanted Sap", "Ichor Vial", "Soul Glass", "Runed Shard", "Silver Filigree", "Mystic Sliver"]
    },
    "Epic": {
        "gather": ["Voidcrystal Fragment", "Starfall Essence", "Chronobark", "Planar Moss", "Ethereal Bloom", "Dreamstone Ore"],
        "hunt": ["Shadowbeast Pelt", "Voidwolf Fang", "Titan Bear Hide", "Starwing Feather", "Primal Claw", "Ethereal Stag Antler"],
        "enemy": ["Voidtouched Relic", "Starcore Fragment", "Planar Essence", "Cosmic Filament", "Ethereal Prism"]
    },
    "Legendary": {
        "gather": ["Dragonbloom", "Phoenix Feather", "Everbloom Petal", "Soul Orchid", "Ancient Myrrh", "Celestial Bark"],
        "hunt": ["Alpha Pelt", "Ancient Antler", "Heart of the Hunt", "Celestial Feather", "Elder Fang", "Primeval Hide"],
        "enemy": ["Dragon Scale", "Void Crystal", "Prismatic Core", "Phoenix Ash", "Eternal Ember", "Celestial Pearl"]
    }
}

# ---- Upgrade Cost Configuration ----
# Note: Gold costs are now calculated dynamically based on level (200 + level * 25)
# These material requirements still apply by rarity
UPGRADE_COSTS = {
    "Weapon": {
        "Common": {"material_count": 3, "quantities": [3, 5, 7]},
        "Uncommon": {"material_count": 3, "quantities": [2, 4, 6]},
        "Rare": {"material_count": 4, "quantities": [2, 3, 4, 5]},
        "Epic": {"material_count": 3, "quantities": [1, 2, 3]},
        "Legendary": {"material_count": 2, "quantities": [1, 2]},
        "Mythic": {"material_count": 2, "quantities": [1, 1]}
    },
    "Armor": {
        "Common": {"material_count": 3, "quantities": [2, 4, 5]},
        "Uncommon": {"material_count": 3, "quantities": [2, 3, 5]},
        "Rare": {"material_count": 3, "quantities": [2, 3, 4]},
        "Epic": {"material_count": 3, "quantities": [1, 2, 3]},
        "Legendary": {"material_count": 2, "quantities": [1, 2]},
        "Mythic": {"material_count": 2, "quantities": [1, 1]}
    }
}

def calculate_upgrade_gold_cost(current_level: int, rarity: str) -> int:
    """Calculate gold cost for any equipment upgrade using the new progressive system."""
    # Base cost: 200 gold + 25 per current level, modified by rarity
    base_cost = 200 + (current_level * 25)
    
    rarity_multipliers = {
        'Common': 1.0,
        'Uncommon': 1.5,
        'Rare': 2.0,
        'Epic': 3.0,
        'Legendary': 4.0,
        'Mythic': 6.0
    }
    
    multiplier = rarity_multipliers.get(rarity, 1.0)
    return int(base_cost * multiplier)

def generate_upgrade_requirements(equipment_type: str, current_rarity: str) -> dict:
    """Generate logical material requirements for upgrading equipment."""
    import random
    
    if current_rarity not in UPGRADE_COSTS[equipment_type]:
        return None
        
    config = UPGRADE_COSTS[equipment_type][current_rarity]
    
    # Use the same logic as crafting recipes for material selection
    available_materials, usable_rarities = get_appropriate_materials_for_rarity(current_rarity)
    
    if not available_materials:
        return None
    
    # Ensure minimum 3 materials and at least 2 of same rarity
    material_count = max(3, config["material_count"])
    
    # Get materials of the same rarity as the item being upgraded
    same_rarity_materials = []
    if current_rarity in UPGRADE_MATERIAL_POOLS:
        for source_type in UPGRADE_MATERIAL_POOLS[current_rarity]:
            same_rarity_materials.extend(UPGRADE_MATERIAL_POOLS[current_rarity][source_type])
    
    materials_needed = {}
    quantities = config["quantities"]
    
    # Add at least 2 materials of the same rarity
    materials_added = 0
    if same_rarity_materials:
        for _ in range(min(2, len(same_rarity_materials), material_count)):
            material = random.choice(same_rarity_materials)
            if material not in materials_needed:  # Avoid duplicates
                qty_index = min(materials_added, len(quantities) - 1)
                materials_needed[material] = quantities[qty_index]
                materials_added += 1
    
    # Fill remaining slots with any appropriate materials
    while materials_added < material_count and len(materials_needed) < material_count:
        material = random.choice(available_materials)
        if material not in materials_needed:  # Avoid duplicates
            qty_index = min(materials_added, len(quantities) - 1)
            materials_needed[material] = quantities[qty_index] if qty_index < len(quantities) else random.choice(quantities)
            materials_added += 1
    
    return {
        "materials": materials_needed
    }

# ---- Expanded Blacksmith Recipe Pools ----
RECIPES = {
    "Common": {
        # 100 common recipes (names and ingredient counts are designed to be valid)
        "Reinforced Leather Armor":{"Crude Leather Scraps":6,"Iron Shard":4},
        "Fine Short Sword":{"Iron Shard":8,"Copper Ore Chunk":6},
        "Hunter's Bow":{"Crude Leather Scraps":4,"Wood Bundle":6},
        "Stout Mace":{"Iron Shard":6,"Wood Bundle":4},
        "Traveler's Spear":{"Iron Shard":5,"Wood Bundle":5},
        "Ranger Cloak":{"Crude Leather Scraps":5,"Silverleaf":3},
        "Apprentice Staff":{"Wood Bundle":8,"Glowcap Mushroom":2},
        "Buckler Shield":{"Iron Shard":5,"Worn Cloth":4},
        "Leather Jerkin":{"Crude Leather Scraps":5,"Thread":2},
        "Bronze Dagger":{"Copper Ore Chunk":6,"Iron Shard":2},
        "Utility Belt":{"Crude Leather Scraps":3,"Wood Bundle":2},
        "Hunting Knife":{"Iron Shard":4,"Wood Bundle":1},
        "Field Kettle":{"Copper Ore Chunk":4,"Wood Bundle":3},
        "Traveling Cloak":{"Worn Cloth":5,"Crude Leather Scraps":2},
        "Simple Quiver":{"Wood Bundle":3,"Crude Leather Scraps":2},
        "Fletcher's Kit":{"Wood Bundle":5,"Iron Shard":1},
        "Farmer's Hoe":{"Iron Shard":3,"Wood Bundle":4},
        "Prospector's Pan":{"Copper Ore Chunk":3,"Wood Bundle":1},
        "Basic Lantern":{"Glass Sliver":4,"Iron Shard":2},
        "Traveler's Boots":{"Crude Leather Scraps":4,"Worn Cloth":1},
        "Field Bandages":{"Worn Cloth":6,"Herbal Stem":1},
        "Small Crossbow":{"Iron Shard":6,"Wood Bundle":4},
        "Tin Shield":{"Copper Ore Chunk":5,"Wood Bundle":2},
        "Stonecutter's Chisel":{"Iron Shard":3,"Pebble Ore":2},
        "Novice Bracers":{"Crude Leather Scraps":3,"Iron Shard":1},
        "Common Amulet":{"Small Gem":1,"Thread":2},
        "Whetstone":{"Rock Shard":3,"Iron Shard":1},
        "Camp Saw":{"Iron Shard":2,"Wood Bundle":2},
        "Fisher's Hook":{"Iron Shard":2,"Wood Bundle":1},
        "Cured Hide":{"Rat Pelt":4,"Crude Leather Scraps":2},
        "Simple Arrows":{"Wood Bundle":2,"Iron Shard":1},
        "Hearth Spit":{"Iron Shard":2,"Wood Bundle":1},
        "Hunter's Hood":{"Crude Leather Scraps":3,"Worn Cloth":2},
        "Leather Gloves":{"Crude Leather Scraps":3,"Thread":1},
        "Minor Tinker Box":{"Rusty Cog":4,"Broken Gear":2},
        "Basic Blunt":{"Iron Shard":4,"Wood Bundle":2},
        "Field Flute":{"Wood Bundle":3,"Small Gem":1},
        "Rusted Pike":{"Iron Shard":5,"Wood Bundle":3},
        "Hunt Satchel":{"Wood Bundle":2,"Crude Leather Scraps":2},
        "Netting Kit":{"Worn Cloth":5,"Thread":2},
        "Traveler's Rations":{"Deer Meat":2,"Rabbit Pelt":1},
        "Minor Torch":{"Wood Bundle":2,"Cloth Strip":1},
        "Hunting Trap":{"Iron Shard":3,"Wood Bundle":4},
        "Fisher's Line":{"Thread":3,"Small Gem":1},
        "Field Map Case":{"Leather Strip":2,"Glass Sliver":1},
        "Common Hook":{"Iron Shard":1,"Wood Bundle":1},
        "Practice Shield":{"Iron Shard":4,"Worn Cloth":2},
        "Sapper's Shovel":{"Iron Shard":5,"Wood Bundle":4},
        "Watchman's Horn":{"Copper Ore Chunk":2,"Small Gem":1},
        "Townsperson's Vest":{"Worn Cloth":6,"Thread":2},
        "Potter's Wheel":{"Clay Lump":6,"Wood Bundle":3},
        "Basic Bell":{"Iron Shard":2,"Small Gem":1},
        "Stable Halter":{"Crude Leather Scraps":3,"Thread":1},
        "Cook's Skillet":{"Iron Shard":3,"Wood Bundle":2},
        "Minor Saw":{"Iron Shard":2,"Wood Bundle":2},
        "Field Rope":{"Thread":4,"Crude Leather Scraps":1},
        "Water Skin":{"Crude Leather Scraps":3,"Worn Cloth":1},
        "Simple Net":{"Worn Cloth":5,"Thread":1},
        "Cold Pack":{"Ice Shard":3,"Herbal Stem":1},
        "Stone Hammer":{"Pebble Ore":4,"Iron Shard":2},
        "Basic Sling":{"Leather Strip":2,"Pebble Ore":4},
        "Starter Trinket":{"Small Gem":1,"Crude Leather Scraps":1},
        "Tinkerer's Spool":{"Rusty Cog":2,"Thread":3},
        "Common Censer":{"Worn Cloth":2,"Small Gem":1},
        "Wooden Mallet":{"Wood Bundle":4,"Iron Shard":1},
        "Field Mirror":{"Glass Sliver":2,"Small Gem":1},
        "Herbal Poultice":{"Herbal Stem":3,"Worn Cloth":2},
        "Sapling Staff":{"Wood Bundle":6,"Crude Leather Scraps":1},
        "Traveler's Satchel":{"Crude Leather Scraps":4,"Thread":2},
        "Common Talisman":{"Pebble Ore":1,"Small Gem":1},
        "Minor Armband":{"Thread":2,"Crude Leather Scraps":1},
        "Leather Apron":{"Crude Leather Scraps":5,"Thread":2},
        "Simple Bridle":{"Crude Leather Scraps":3,"Thread":1},
        "Rough Cloak Pin":{"Small Gem":1,"Iron Shard":1},
        "Field Sewing Kit":{"Thread":6,"Pebble Ore":1},
        "Common Lantern Oil":{"Coal Pebble":3,"Salt Crystal":1},
        "Meadow Basket":{"Wood Bundle":4,"Thread":1},
        "Small Tuning Fork":{"Iron Shard":1,"Small Gem":1},
        "Basic Cloak Hood":{"Worn Cloth":3,"Thread":1},
        "Common Flail":{"Iron Shard":5,"Worn Cloth":2},
        "Practice Dagger":{"Iron Shard":4,"Wood Bundle":1},
        "Hunter's Bib":{"Crude Leather Scraps":3,"Thread":1},
        "Simple Hook Trap":{"Iron Shard":2,"Wood Bundle":2},
        "Field Grinder":{"Rock Shard":4,"Iron Shard":1},
        "Common Rope Coil":{"Thread":6,"Wood Bundle":1},
        "Starter Rod":{"Wood Bundle":6,"Iron Shard":1},
        "Travel Mug":{"Clay Lump":3,"Glass Sliver":1},
        "Bone Comb":{"Bone Chip":2,"Small Gem":1},
        "Guard Spike":{"Iron Shard":3,"Wood Bundle":2},
        "Simple Brooch":{"Small Gem":1,"Thread":1},
        "Patchwork Boots":{"Worn Cloth":5,"Crude Leather Scraps":2},
    },
    "Rare": {
        # 75 rare recipes
        "Moonlit Rapier":{"Obsidian Fragment":5,"Moonpetal Herb":4,"Glowcap Mushroom":3},
        "Stormforged Warhammer":{"Obsidian Fragment":4,"Ichor Vial":3,"Enchanted Sap":3},
        "Forestwarden Armor":{"Bloodthorn Herb":4,"Tainted Wolf Hide":3,"Glowcap Mushroom":3},
        "Shadowstep Boots":{"Void Resin":3,"Worn Cloth":6,"Silverleaf":4},
        "Gale Longbow":{"Enchanted Sap":4,"Obsidian Fragment":3,"Wood Bundle":8},
        "Frostbrand Blade":{"Soul Glass":2,"Obsidian Fragment":4,"Iron Shard":8},
        "Healer's Vestments":{"Moonpetal Herb":5,"Worn Cloth":8,"Silverleaf":4},
        "Psi-Forged Knuckles":{"Soul Glass":3,"Iron Shard":8,"Copper Ore Chunk":6},
        "Lucent Poniard":{"Obsidian Fragment":3,"Silverleaf":4,"Small Gem":2},
        "Echoing Helm":{"Iron Shard":6,"Obsidian Fragment":2,"Glowcap Mushroom":1},
        "Sable Cloak":{"Worn Cloth":8,"Silverleaf":3,"Crude Leather Scraps":4},
        "Warden's Greaves":{"Iron Shard":8,"Tainted Wolf Hide":2,"Bloodthorn Herb":2},
        "Spear of the Vale":{"Obsidian Fragment":4,"Wood Bundle":10,"Moonpetal Herb":2},
        "Runed Buckler":{"Soul Glass":2,"Iron Shard":6,"Small Gem":1},
        "Harvest Sickle":{"Obsidian Fragment":2,"Iron Shard":4,"Wood Bundle":3},
        "Mistcaller Horn":{"Enchanted Sap":3,"Glass Sliver":2,"Small Gem":1},
        "Gloom Carapace":{"Tainted Wolf Hide":4,"Void Resin":3,"Iron Shard":6},
        "Stargazer Rod":{"Soul Glass":3,"Moonpetal Herb":4,"Glass Sliver":2},
        "Tempest Bracer":{"Obsidian Fragment":3,"Iron Shard":6,"Enchanted Sap":2},
        "Silverthread Robe":{"Silverleaf":4,"Worn Cloth":10,"Moonpetal Herb":2},
        "Viper's Fang":{"Obsidian Fragment":3,"Tainted Wolf Hide":2,"Small Gem":1},
        "Stonebreak Maul":{"Iron Shard":10,"Obsidian Fragment":2,"Wood Bundle":5},
        "Seawarden Trident":{"Obsidian Fragment":4,"Sunscale Marlin":1,"Prismatic Core":1},
        "Windshaper Bow":{"Enchanted Sap":4,"Wood Bundle":12,"Silverleaf":3},
        "Glacial Glaive":{"Soul Glass":3,"Obsidian Fragment":4,"Ice Shard":3},
        "Thornbind Vest":{"Bloodthorn Herb":5,"Crude Leather Scraps":8,"Silverleaf":2},
        "Nightwalker's Boots":{"Void Resin":4,"Worn Cloth":6,"Small Gem":1},
        "Ironroot Shield":{"Iron Shard":10,"Wood Bundle":4,"Obsidian Fragment":1},
        "Emberhand Gloves":{"Abyssal Lanternfish":1,"Iron Shard":6,"Glowcap Mushroom":2},
        "Gilded Rapier":{"Iron Shard":8,"Small Gem":2,"Obsidian Fragment":1},
        "Barbed Chakram":{"Iron Shard":6,"Wood Bundle":6,"Small Gem":1},
        "Wyrmcaller Amulet":{"Dragon Scale":1,"Prismatic Core":1,"Moonpetal Herb":3},
        "Skywatcher's Helm":{"Iron Shard":8,"Glass Sliver":2,"Small Gem":1},
        "Ghostleaf Quiver":{"Silverleaf":6,"Wood Bundle":4,"Crude Leather Scraps":2},
        "Riftstone Axe":{"Obsidian Fragment":6,"Iron Shard":8,"Void Resin":2},
        "Sunforged Shield":{"Prismatic Core":1,"Iron Shard":10,"Wood Bundle":6},
        "Tidewoven Cloak":{"Sunscale Marlin":1,"Worn Cloth":8,"Silverleaf":3},
        "Seeker's Compass":{"Small Gem":2,"Glass Sliver":2,"Iron Shard":1},
        "Hunter's Longknife":{"Iron Shard":8,"Crude Leather Scraps":3,"Wood Bundle":2},
        "Bramble Harness":{"Tainted Wolf Hide":5,"Crude Leather Scraps":4,"Bloodthorn Herb":2},
        "Stormforged Spurs":{"Obsidian Fragment":3,"Iron Shard":6,"Silverleaf":1},
        "Hearthwarden Mace":{"Iron Shard":8,"Wood Bundle":4,"Moonpetal Herb":1},
        "Mistveil Hood":{"Worn Cloth":10,"Void Resin":2,"Silverleaf":2},
        "Siren's Lute":{"Wood Bundle":8,"Small Gem":2,"Glass Sliver":1},
        "Farseer's Lens":{"Glass Sliver":4,"Small Gem":2,"Obsidian Fragment":1},
        "Galeplate Boots":{"Iron Shard":8,"Wood Bundle":6,"Enchanted Sap":2},
        "Bloodroot Greaves":{"Bloodthorn Herb":6,"Iron Shard":6,"Tainted Wolf Hide":2},
        "Ironbloom Blade":{"Obsidian Fragment":5,"Iron Shard":10,"Silverleaf":2},
        "Sunspear":{"Prismatic Core":1,"Iron Shard":12,"Wood Bundle":6},
        "Warden's Band":{"Small Gem":2,"Iron Shard":2,"Silverleaf":1},
        "Ebonthorn Cloak":{"Void Resin":4,"Tainted Wolf Hide":3,"Worn Cloth":6},
        "Frostweave Gloves":{"Soul Glass":2,"Moonpetal Herb":3,"Worn Cloth":6},
        "Runecarved Blade":{"Obsidian Fragment":6,"Soul Glass":2,"Prismatic Core":1},
        "Aegis Guard":{"Iron Shard":12,"Prismatic Core":1,"Wood Bundle":8},
        "Luminous Circlet":{"Small Gem":3,"Glass Sliver":2,"Silverleaf":2},
        "Thundershock Gauntlets":{"Ichor Vial":3,"Iron Shard":6,"Enchanted Sap":3},
        "Bramblebrand Axe":{"Obsidian Fragment":5,"Iron Shard":10,"Bloodthorn Herb":2},
        "Seabroken Sabre":{"Sunscale Marlin":1,"Obsidian Fragment":4,"Iron Shard":8},
        "Stormbound Helm":{"Iron Shard":10,"Glass Sliver":2,"Enchanted Sap":3},
        "Wispcatcher Net":{"Worn Cloth":8,"Silverleaf":4,"Thread":3},
        "Sage's Talisman":{"Moonpetal Herb":4,"Small Gem":2,"Soul Glass":1},
    },
    "Uncommon": {
        # 30 uncommon recipes
        "Reinforced Chainmail":{"Brightstone Ore":4,"Thick Boar Hide":3,"Polished Bone":2},
        "Silver Edge Blade":{"Brightstone Ore":6,"Dewleaf":2,"Quality Hide":1},
        "Hunter's Compound Bow":{"Solid Oak Bark":4,"Keen Wolf Fang":2,"Sturdy Antler Tip":1},
        "Ironbound Mace":{"Brightstone Ore":5,"Refined Clay":3,"Sharp Talon":1},
        "Veteran's Spear":{"Brightstone Ore":4,"Solid Oak Bark":3,"Silver Fox Pelt":2},
        "Scout's Cloak":{"Quality Hide":3,"Dewleaf":2,"Gleaming Pebble":2},
        "Adept's Staff":{"Solid Oak Bark":6,"Ember Coal":2,"Crystal Sand":1},
        "Guardian Shield":{"Brightstone Ore":4,"Quality Cloth":3,"Polished Bone":2},
        "Studded Jerkin":{"Thick Boar Hide":4,"Quality Cloth":2,"Sharp Metal Shard":1},
        "Steel Dagger":{"Brightstone Ore":5,"Silver Fox Pelt":1,"Gleaming Coin":1},
        "Explorer's Pack":{"Quality Hide":3,"Solid Oak Bark":2,"Refined Clay":1},
        "Keen Hunting Knife":{"Brightstone Ore":3,"Solid Oak Bark":2,"Sharp Talon":1},
        "Mason's Hammer":{"Brightstone Ore":4,"Refined Clay":3,"Smooth Stone":2},
        "Ranger's Cloak":{"Quality Hide":4,"Dewleaf":3,"Pristine Feather":1},
        "Enhanced Quiver":{"Solid Oak Bark":3,"Quality Hide":2,"Bright Gem Shard":1},
        "Artisan's Tools":{"Brightstone Ore":3,"Crystal Sand":2,"Minor Rune Stone":1},
        "Farmer's Improved Hoe":{"Brightstone Ore":2,"Solid Oak Bark":3,"Ember Coal":1},
        "Prospector's Kit":{"Brightstone Ore":2,"Refined Clay":2,"Clean Vial":1},
        "Enhanced Lantern":{"Crystal Sand":3,"Brightstone Ore":2,"Fine Thread":1},
        "Marching Boots":{"Quality Hide":3,"Quality Cloth":2,"Dense Fur Patch":1},
        "Medic's Kit":{"Quality Cloth":4,"Dewleaf":2,"Clean Vial":1},
        "Heavy Crossbow":{"Brightstone Ore":5,"Solid Oak Bark":4,"Polished Claw":1},
        "Iron Shield":{"Brightstone Ore":4,"Quality Hide":2,"Smooth Stone":2},
        "Stonemason's Chisel":{"Brightstone Ore":2,"Crystal Sand":2,"Gleaming Pebble":1},
        "Warrior's Bracers":{"Quality Hide":2,"Brightstone Ore":2,"Sharp Metal Shard":1},
        "Quality Amulet":{"Bright Gem Shard":1,"Fine Thread":2,"Minor Rune Stone":1},
        "Professional Whetstone":{"Crystal Sand":2,"Brightstone Ore":1,"Smooth Stone":1},
        "Woodsman's Saw":{"Brightstone Ore":2,"Solid Oak Bark":2,"Sharp Talon":1},
        "Angler's Hook":{"Brightstone Ore":2,"Fine Thread":1,"Clean Vial":1},
        "Treated Hide":{"Quality Hide":3,"Thick Boar Hide":2,"Dewleaf":1},
    },
    "Rare": {
        # 30 rare recipes
        "Enchanted Chainmail":{"Glowcap Mushroom":3,"Moonpetal Herb":2,"Tainted Wolf Hide":4},
        "Moonlit Blade":{"Obsidian Fragment":4,"Silverleaf":3,"Dire Boar Tusk":1},
        "Elven Longbow":{"Elder Bark":3,"Griffon Feather":2,"Stag Antler":1},
        "Rune-etched Mace":{"Obsidian Fragment":3,"Bloodthorn Herb":2,"Wolfsbane Fang":1},
        "Shadowtip Spear":{"Obsidian Fragment":3,"Elder Bark":2,"Dire Claw":2},
        "Nightshade Cloak":{"Nightshade Flower":4,"Tainted Wolf Hide":3,"Singing Moss":1},
        "Warlock's Staff":{"Elder Bark":5,"Ghost Mushroom":2,"Silversap":1},
        "Aegis of Warding":{"Obsidian Fragment":3,"Ironbloom":3,"Prowler Fur":2},
        "Shadowweave Armor":{"Void Lichen":3,"Tainted Wolf Hide":4,"Crimson Thorn":1},
        "Void-touched Dagger":{"Obsidian Fragment":4,"Echo Root":2,"Dire Claw":1},
        "Mystic Satchel":{"Nightshade Flower":2,"Elder Bark":2,"Windflower":1},
        "Fang Blade":{"Wolfsbane Fang":3,"Obsidian Fragment":2,"Deepcoal Nugget":1},
        "Sorcerer's Orb":{"Shimmerleaf":3,"Ghost Mushroom":2,"Frostbark":1},
        "Drakescale Cloak":{"Tainted Wolf Hide":3,"Nightshade Flower":2,"Glistening Resin":1},
        "Arcane Quiver":{"Elder Bark":2,"Moonvine":2,"Stormroot":1},
        "Enchanter's Kit":{"Lotus Shard":2,"Velvet Moss":1,"Hidden Pearl":1},
        "Druid's Hoe":{"Elder Bark":2,"Bloodthorn Herb":2,"Wisp Bloom":1},
        "Geomancer's Pick":{"Obsidian Fragment":2,"Bloodroot":1,"Thunder Bloom":1},
        "Arcane Lantern":{"Silver Spore":2,"Obsidian Fragment":1,"Ironroot":1},
        "Shadowstep Boots":{"Void Lichen":2,"Tainted Wolf Hide":2,"Echo Root":1},
        "Healer's Supplies":{"Moonpetal Herb":3,"Silverleaf":2,"Glistening Resin":1},
        "Siege Crossbow":{"Obsidian Fragment":4,"Elder Bark":3,"Dire Boar Tusk":1},
        "Dragonscale Shield":{"Tainted Wolf Hide":3,"Obsidian Fragment":2,"Stag Antler":1},
        "Runesmith's Tools":{"Obsidian Fragment":2,"Shimmerleaf":1,"Deepcoal Nugget":1},
        "Berserker's Bracers":{"Dire Claw":2,"Wolfsbane Fang":1,"Prowler Fur":1},
        "Mystic Pendant":{"Ghost Mushroom":1,"Silversap":1,"Moonvine":1},
        "Voidstone Whetstone":{"Void Lichen":2,"Obsidian Fragment":1,"Frostbark":1},
        "Ranger's Axe":{"Obsidian Fragment":2,"Elder Bark":2,"Griffon Feather":1},
        "Spellcaster's Focus":{"Silverleaf":2,"Windflower":1,"Hidden Pearl":1},
        "Battlehide Armor":{"Tainted Wolf Hide":4,"Dire Boar Tusk":2,"Bloodthorn Herb":1},
    },
    "Epic": {
        # 20 epic recipes
        "Voidforged Plate":{"Voidcrystal Fragment":2,"Shadowbeast Pelt":3,"Starfall Essence":1},
        "Astral Greatsword":{"Starfall Essence":3,"Voidwolf Fang":2,"Chronobark":1},
        "Starweaver Bow":{"Chronobark":2,"Starwing Feather":2,"Planar Moss":1},
        "Nethermancer's Rod":{"Voidcrystal Fragment":3,"Ethereal Bloom":1,"Dreamstone Ore":1},
        "Cosmic Halberd":{"Starfall Essence":2,"Titan Bear Hide":2,"Celestial Sap":1},
        "Dreamwalker Robes":{"Ethereal Bloom":2,"Phantom Fox Tail":2,"Infinity Petal":1},
        "Planar Staff":{"Chronobark":3,"Voidcrystal Fragment":1,"Astral Root":1},
        "Void Aegis":{"Voidcrystal Fragment":2,"Shadowbeast Pelt":2,"Nexus Spore":1},
        "Starlight Mail":{"Starfall Essence":2,"Astral Prowler Fur":2,"Planar Moss":1},
        "Dimensional Blade":{"Voidcrystal Fragment":2,"Starfall Essence":1,"Nexus Drake Scale":1},
        "Ethereal Cloak":{"Ethereal Bloom":3,"Phantom Fox Tail":1,"Dreamstone Ore":1},
        "Cosmic Dagger":{"Starfall Essence":2,"Primal Claw":1,"Celestial Sap":1},
        "Voidcaller Orb":{"Voidcrystal Fragment":2,"Ethereal Stag Antler":1,"Infinity Petal":1},
        "Starbound Shield":{"Starfall Essence":2,"Chronobark":2,"Astral Root":1},
        "Planar Armor":{"Planar Moss":3,"Voidcrystal Fragment":1,"Dreamstone Ore":1},
        "Astral Spear":{"Chronobark":2,"Starwing Feather":1,"Nexus Spore":1},
        "Void Hammer":{"Voidcrystal Fragment":3,"Titan Bear Hide":1,"Ethereal Bloom":1},
        "Cosmic Crossbow":{"Starfall Essence":2,"Chronobark":1,"Primal Claw":1},
        "Ethereal Gauntlets":{"Ethereal Bloom":1,"Astral Prowler Fur":1,"Celestial Sap":1},
        "Nexus Warden Helm":{"Voidcrystal Fragment":1,"Starfall Essence":1,"Nexus Drake Scale":1},
    },
    # Mythic items removed - only available from enemy drops and treasure chests
    "Legendary": {
        # 30 legendary recipes
        "Dragonsong Greatsword":{"Dragon Scale":2,"Void Crystal":1,"Obsidian Fragment":6},
        "Starbound Staff":{"Soul Glass":4,"Abyssal Lanternfish":2,"Phoenix Feather":1},
        "Crown of the Ancients":{"Prismatic Core":1,"Everbloom Petal":2,"Moonpetal Herb":6},
        "Thunderlord Maul":{"Void Crystal":1,"Ichor Vial":5,"Enchanted Sap":6},
        "Nightveil Armor":{"Void Crystal":1,"Void Resin":6,"Tainted Wolf Hide":5},
        "Sea King Trident":{"Prismatic Core":1,"Sunscale Marlin":1,"Obsidian Fragment":6},
        "Aetheric Greatbow":{"Prismatic Core":1,"Starwhale Fry":1,"Enchanted Sap":8},
        "Phoenixflame Blade":{"Phoenix Feather":2,"Dragon Scale":1,"Ichor Vial":4},
        "Celestial Aegis":{"Prismatic Core":2,"Void Crystal":1,"Dragon Scale":2},
        "Eternal Harp":{"Prismatic Core":1,"Starforged Chip":1,"Glass Sliver":6},
        "Primordial Spear":{"Primordial Seed":1,"Dragon Scale":1,"Obsidian Fragment":8},
        "Voidstorm Mantle":{"Void Crystal":2,"Void Resin":6,"Soul Glass":3},
        "Ocean's Wrath Trident":{"Prismatic Core":1,"Sunscale Marlin":2,"Abyssal Lanternfish":1},
        "Skybreaker Halberd":{"Starforged Chip":1,"Obsidian Fragment":8,"Iron Shard":12},
        "Dawnbringer Mail":{"Prismatic Core":1,"Dragon Scale":3,"Everbloom Petal":2},
        "Nightmare Spine":{"Void Crystal":2,"Prismatic Core":1,"Ichor Vial":6},
        "Starseed Staff":{"Prismatic Core":1,"Elderflower Core":1,"Soul Glass":4},
        "Dragonheart Plate":{"Dragon Scale":4,"Prismatic Core":1,"Void Resin":3},
        "Astral Pike":{"Starforged Chip":1,"Prismatic Core":1,"Obsidian Fragment":10},
        "Worldroot Bow":{"Primordial Seed":1,"Wood Bundle":20,"Prismatic Core":1},
        "Celestium Crown":{"Prismatic Core":2,"Small Gem":4,"Starforged Chip":1},
        "Eclipse Blade":{"Void Crystal":3,"Prismatic Core":1,"Obsidian Fragment":10},
        "Oceanlord's Coronet":{"Prismatic Core":1,"Abyssal Lanternfish":2,"Sunscale Marlin":2},
        "Vortex Shield":{"Void Crystal":2,"Obsidian Fragment":8,"Iron Shard":10},
        "Sunderer's Maul":{"Starforged Chip":1,"Dragon Scale":2,"Iron Shard":14},
        "Celestial Mantle":{"Prismatic Core":1,"Everbloom Petal":3,"Moonpetal Herb":6},
        "Empyrean Greaves":{"Starforged Chip":1,"Prismatic Core":1,"Dragon Scale":2},
        "Abyssal Chains":{"Void Crystal":3,"Abyssal Lanternfish":2,"Obsidian Fragment":6},
        "Heart of the Forge":{"Prismatic Core":1,"Starforged Chip":1,"Primordial Seed":1},
        "Genesis Harbinger":{"Prismatic Core":2,"Dragon Scale":3,"Void Crystal":2},
    }
}

# Explicit crafted item stats (type + stat). This ensures blacksmith shows exact weapon dX or armor values.
ITEM_STATS = {
    # Common
    "Reinforced Leather Armor": ("Armor", 3),
    "Fine Short Sword": ("Weapon", "Short Sword"),
    "Hunter’s Bow": ("Weapon", "Short Bow"),
    "Stout Mace": ("Weapon", "Mace"),
    "Traveler’s Spear": ("Weapon", "Spear"),
    "Ranger Cloak": ("Armor", 1),
    "Apprentice Staff": ("Weapon", "Quarterstaff"),
    "Buckler Shield": ("Armor", 1),
    # Rare
    "Moonlit Rapier": ("Weapon", "Rapier"),
    "Stormforged Warhammer": ("Weapon", "Warhammer"),
    "Forestwarden Armor": ("Armor", 4),
    "Shadowstep Boots": ("Armor", 1),
    "Gale Longbow": ("Weapon", "Long Bow"),
    "Frostbrand Blade": ("Weapon", "Long Sword"),
    "Healer’s Vestments": ("Armor", 2),
    "Psi-Forged Knuckles": ("Weapon", "Dagger"),
    # Legendary
    "Dragonsong Greatsword": ("Weapon", "Great Sword"),
    "Starbound Staff": ("Weapon", "Quarterstaff"),
    "Crown of the Ancients": ("Trinket", None),
    "Thunderlord Maul": ("Weapon", "Maul"),
    "Nightveil Armor": ("Armor", 6),
    "Sea King Trident": ("Weapon", "Trident"),
    # Mythic Weapons - Ultra rare drops only
    "Worldrender Blade": ("Weapon", "Worldrender Blade"),
    "Voidcaller Staff": ("Weapon", "Voidcaller Staff"), 
    "Genesis Hammer": ("Weapon", "Genesis Hammer"),
    "Starfall Bow": ("Weapon", "Starfall Bow"),
    "Omnislayer Dagger": ("Weapon", "Omnislayer Dagger"),
    "Realitys Edge": ("Weapon", "Realitys Edge"),
    "Divine Executioner": ("Weapon", "Divine Executioner"),
    "Cosmic Ripper": ("Weapon", "Cosmic Ripper"),
    "Eternity Cleaver": ("Weapon", "Eternity Cleaver"),
    "Chaos Incarnate": ("Weapon", "Chaos Incarnate"),
}

CONSUMABLE_STATS = {
    "Small Health Potion": ("Heal", 8),
    # add more consumables here if needed, e.g. Large Health Potion
}

def get_item_stats(name: str) -> Optional[Tuple[str, Optional[int]]]:
    """Return (type, stat) where type is 'Weapon'/'Armor'/'Trinket' and stat is weapon_base or armor value.
    For weapons, stat is the weapon base string (to look up dX via WEAPON_BASE_DICE).
    For armor, stat is an integer armor value.
    """
    info = ITEM_STATS.get(name)
    if info:
        typ, stat = info
        if typ == "Weapon" and isinstance(stat, str):
            # return die if available
            die = WEAPON_BASE_DICE.get(stat)
            return ("Weapon", die if die is not None else None)
        return (typ, stat)
    # check consumables (potions etc.)
    cinfo = CONSUMABLE_STATS.get(name)
    if cinfo:
        return cinfo
    return None

TAVERN_DRINKS = {
    "Double XP Draught":{"price":220,"effect":"2x_xp"},
    "Battle Bitter (+1 Damage today)":{"price":220,"effect":"+1_dmg"},
}

# ------------- Models -------------

@dataclass
class Gear:
    name: str
    rarity: str
    type: str  # "Weapon" or "Armor" or "Jewelry"
    level: int = 1  # Equipment level (1-20)
    weapon_base: Optional[str] = None
    armor_value: int = 0
    jewelry_type: Optional[str] = None  # "Necklace" or "Ring"
    stat_bonus: Dict[str, int] = field(default_factory=dict)  # stat bonuses like {"strength": 1, "dexterity": 2}
    level_damage: Optional[int] = None  # Actual damage for weapons (base + level progression)
    level_armor: Optional[int] = None   # Actual armor for armor (base + level progression)
    gear_id: str = field(default_factory=lambda: str(random.randint(100000, 999999)))  # Unique identifier for this gear instance

@dataclass
class Character:
    name: str
    race: str
    cls: str
    subclass: str
    gender: str
    weapon: str
    weapon_rarity: str = "Common"
    hp: int = 30
    max_hp: int = 30
    armor: int = 1
    level: int = 1
    xp: int = 0
    xp_to_next: int = 200
    attacks: List[str] = field(default_factory=list)
    inventory: Dict[str, Dict[str, int]] = field(default_factory=dict)
    gear: Dict[str, Optional[Gear]] = field(default_factory=lambda: {"Weapon": None, "Armor": None, "Necklace": None, "Ring1": None, "Ring2": None})
    daily_done: Dict[str, bool] = field(default_factory=lambda: {"Fishing": False, "Gathering": False, "Hunting": False})
    double_xp_today: bool = False
    plus1_dmg_today: bool = False
    can_rest: bool = False
    background_story: str = ""
    str_stat: int = 10
    skill_points: int = 0
    talents: Dict[str, int] = field(default_factory=lambda: {"Offense":0,"Defense":0})
    is_npc: bool = False
    # New ability scores - start at 0, add racial and class bonuses
    strength: int = 0
    dexterity: int = 0
    constitution: int = 0
    intelligence: int = 0
    wisdom: int = 0
    charisma: int = 0
    # Special abilities - once per battle flags
    racial_used: bool = False
    # NPC personality and build preferences
    personality: str = ""
    stat_priorities: List[str] = field(default_factory=list)

    def add_item(self, name: str, rarity: str, qty: int = 1):
        ensure_item(self.inventory, name, rarity, qty)
        # Update GUI stats if available
        update_gui_stats()

    def spend_item(self, name: str, qty: int = 1) -> bool:
        if name in self.inventory and self.inventory[name]["qty"] >= qty:
            self.inventory[name]["qty"] -= qty
            if self.inventory[name]["qty"] <= 0:
                del self.inventory[name]
            # Update GUI stats if available
            update_gui_stats()
            return True
        return False

    def heal(self, amount: int):
        self.hp = clamp(self.hp + amount, 0, self.max_hp)
        # Update GUI stats if available
        update_gui_stats()
    
    def take_damage(self, amount: int):
        """Take damage and update GUI"""
        self.hp = clamp(self.hp - amount, 0, self.max_hp)
        # Update GUI stats if available
        update_gui_stats()
    
    def set_hp(self, new_hp: int):
        """Set HP directly and update GUI"""
        self.hp = clamp(new_hp, 0, self.max_hp)
        # Update GUI stats if available
        update_gui_stats()
    
    def equip_gear(self, slot: str, gear_item):
        """Equip gear and update GUI"""
        self.gear[slot] = gear_item
        # Update GUI stats if available
        update_gui_stats()
    
    def get_equipment_stat_bonus(self, stat_name: str) -> int:
        """Get total stat bonus from all equipped items."""
        total_bonus = 0
        
        # Check all equipped gear for stat bonuses
        for gear_item in self.gear.values():
            if gear_item and gear_item.stat_bonus:
                total_bonus += gear_item.stat_bonus.get(stat_name, 0)
        
        return total_bonus
    
    def get_equipment_max_hp_bonus(self) -> int:
        """Get total max HP bonus from all equipped items."""
        total_bonus = 0
        
        # Check all equipped gear for max_hp bonuses
        for gear_item in self.gear.values():
            if gear_item and gear_item.stat_bonus:
                total_bonus += gear_item.stat_bonus.get("max_hp", 0)
        
        return total_bonus
    
    def get_effective_strength(self) -> int:
        """Get total strength including equipment bonuses."""
        return self.strength + self.get_equipment_stat_bonus("strength")
    
    def get_effective_dexterity(self) -> int:
        """Get total dexterity including equipment bonuses."""
        return self.dexterity + self.get_equipment_stat_bonus("dexterity")
    
    def get_effective_constitution(self) -> int:
        """Get total constitution including equipment bonuses."""
        return self.constitution + self.get_equipment_stat_bonus("constitution")
    
    def get_effective_intelligence(self) -> int:
        """Get total intelligence including equipment bonuses."""
        return self.intelligence + self.get_equipment_stat_bonus("intelligence")
    
    def get_effective_wisdom(self) -> int:
        """Get total wisdom including equipment bonuses."""
        return self.wisdom + self.get_equipment_stat_bonus("wisdom")
    
    def get_effective_charisma(self) -> int:
        """Get total charisma including equipment bonuses."""
        return self.charisma + self.get_equipment_stat_bonus("charisma")
    
    def get_effective_max_hp(self) -> int:
        """Get total max HP including equipment bonuses."""
        return self.max_hp + self.get_equipment_max_hp_bonus()

def add_gear_to_inventory(player: Character, gear: Gear):
    """Add a gear item back to inventory preserving its locked level."""
    item_entry = player.inventory.get(gear.name, {"rarity": gear.rarity, "qty": 0, "level": gear.level})
    ensure_item(player.inventory, gear.name, gear.rarity, 1)
    # Lock the level to this specific gear piece - it should never change
    player.inventory[gear.name]["level"] = gear.level
    player.inventory[gear.name]["level_locked"] = True

def add_equipment_drop(player: Character, item_name: str, rarity: str, qty: int = 1, level: int = 1):
    """Add equipment drop to inventory with specified level (defaults to 1)."""
    # Check if this is equipment by looking at item name patterns
    is_equipment = (is_weapon_item(item_name) or is_armor_item(item_name) or 
                   any(jewelry_type in item_name.lower() for jewelry_type in ['ring', 'necklace', 'amulet', 'pendant']))
    
    if is_equipment:
        # For equipment, ensure level is preserved and locked
        for _ in range(qty):
            item_entry = player.inventory.get(item_name, {"rarity": rarity, "qty": 0, "level": level})
            ensure_item(player.inventory, item_name, rarity, 1)
            # Force the level to be locked - this is the definitive level for this equipment
            player.inventory[item_name]["level"] = level
            player.inventory[item_name]["level_locked"] = True  # Mark as level-locked
    else:
        # For non-equipment, use regular ensure_item
        ensure_item(player.inventory, item_name, rarity, qty)

def get_equipment_level(player: Character, item_name: str, default_level: int = 1) -> int:
    """Get the locked level for a piece of equipment, ensuring it never changes."""
    item_entry = player.inventory.get(item_name, {})
    
    # If the item has a locked level, use it
    if "level" in item_entry:
        level = item_entry["level"]
        # Mark it as locked to prevent future changes
        item_entry["level_locked"] = True
        return level
    
    # If no level exists, set it to the default and lock it
    if item_name in player.inventory:
        player.inventory[item_name]["level"] = default_level
        player.inventory[item_name]["level_locked"] = True
    
    return default_level

@dataclass
class GameState:
    theme: str = ""
    use_colors: bool = True
    dice_mode: str = "GM"  # "PLAYER" or "GM"
    difficulty: str = "easy"  # easy/hard/impossible
    players: List[Character] = field(default_factory=list)
    shared_inventory: bool = True
    day: int = 1
    completed_quest_today: bool = False
    rules_override_text: str = ""
    # Daily-generated content
    market_stock: Dict[str, dict] = field(default_factory=dict)
    daily_quests: List[dict] = field(default_factory=list)
    daily_recipes: Dict[str, Dict[str, Dict[str, int]]] = field(default_factory=dict)
    quest_board: Dict = field(default_factory=dict)

    def any_player(self) -> Character:
        return self.players[0]

    def inventories(self) -> List[Dict[str, Dict[str, int]]]:
        if self.shared_inventory:
            return [self.players[0].inventory]
        else:
            return [p.inventory for p in self.players]

# ------------- Dice Handling -------------

def player_or_gm_roll(gs: GameState, sides: int, label: str = "") -> int:
    if gs.dice_mode == "PLAYER":
        while True:
            s = ask(f"Roll a d{sides}{' for '+label if label else ''} and enter the result: ").strip()
            if s.isdigit():
                val = int(s)
                if 1 <= val <= sides:
                    return val
            print(f"Please enter an integer between 1 and {sides}.")
    else:
        val = roll_dice(sides)
        print(f"(Rolled d{sides}{' for '+label if label else ''}: {val})")
        return val

# ------------- Character Creation -------------

def pick_theme(gs: GameState):
    # Theme removed — keep placeholder for compatibility
    gs.theme = ""

def pick_dice(gs: GameState):
    # Use a single block print for the menu so the separator appears once
    print_block(["", "Do you have your own dice, or should I roll for you?",
                 "1) I have dice (I will input my rolls)", "2) You roll for me"])
    ans = choice_1to5("Choose 1–2: ")
    gs.dice_mode = "PLAYER" if ans == "1" else "GM"
    print(f"Dice mode → {gs.dice_mode}")

def pick_color(gs: GameState):
    """Ask the player if they'd like colored output (may not display well on some phones)."""
    print("\nColor output makes items and rarities look nicer in supported terminals.")
    print("1) Enable colors")
    print("2) Disable colors (better for basic phones)")
    ans = choice_1to5("Choose 1–2: ")
    gs.use_colors = (ans == '1')
    global COLOR_ENABLED
    COLOR_ENABLED = gs.use_colors
    print(f"Colors {'enabled' if COLOR_ENABLED else 'disabled'}.")

def pick_party(gs: GameState) -> tuple:
    print("\nFirst, how many NPCs would you like in your party?")
    print("1) 0 NPCs (No AI companions)")
    print("2) 1 NPC (One AI companion)")
    print("3) 2 NPCs (Two AI companions)")
    print("4) 3 NPCs (Three AI companions)")
    ans = choice_1to5("Choose 1–4: ")
    npc_counts = {"1": 0, "2": 1, "3": 2, "4": 3}
    desired_npcs = npc_counts.get(ans, 0)
    
    print(f"\nYou selected {desired_npcs} NPC(s).")
    print("Now, how many human players will be playing?")
    print("1) 1 Human player")
    print("2) 2 Human players")
    print("3) 3 Human players")
    print("4) 4 Human players")
    ans2 = choice_1to5("Choose 1–4: ")
    human_counts = {"1": 1, "2": 2, "3": 3, "4": 4}
    desired_humans = human_counts.get(ans2, 1)
    
    # Calculate final party composition
    total_party = desired_humans + desired_npcs
    if total_party > 4:
        actual_npcs = 4 - desired_humans  # Human count takes priority
        print(f"\nNote: Party size limited to 4 maximum.")
        print(f"Final party: {desired_humans} human(s) + {actual_npcs} NPC(s) = {desired_humans + actual_npcs} total")
    else:
        actual_npcs = desired_npcs
        print(f"Final party: {desired_humans} human(s) + {actual_npcs} NPC(s) = {total_party} total")
    
    return desired_humans, actual_npcs

def pick_difficulty(gs: GameState):
    print("\nChoose difficulty:")
    print("1) easy — death sends you back to town")
    print("2) hard — death sends you back to town and lose half your gold")
    print("3) impossible — death ends the game")
    ans = choice_1to5("Choose 1–3: ")
    gs.difficulty = {"1":"easy","2":"hard","3":"impossible"}.get(ans, "easy")
    print(f"Difficulty → {gs.difficulty}")

def pick_players_and_inventory(gs: GameState, human_count: int, npc_count: int):
    print(f"\nCreating {human_count} human player(s) and {npc_count} NPC(s)")
    
    print("\nInventory mode:")
    print("1) Shared Inventory")
    print("2) Separate Inventories")
    ans2 = choice_1to5("Choose 1–2: ")
    gs.shared_inventory = (ans2 == "1")

    # Create human players
    for i in range(human_count):
        c = build_character(i+1)
        gs.players.append(c)
        # Require the player to craft a background story immediately after character creation
        try:
            build_background_story(c, gs)
        except Exception:
            # If something goes wrong, continue without blocking (fallback)
            pass

    # Create NPC party members
    for i in range(npc_count):
        # Use first human player as reference, or create a balanced NPC if no humans
        reference_player = gs.players[0] if gs.players else None
        npc = build_npc_party_member(reference_player, i+1)
        gs.players.append(npc)

def ask_gender() -> str:
    print("\nCharacter gender?")
    print("1) Male")
    print("2) Female")
    print("3) Non-binary")
    print("4) Prefer not to say")
    print("5) Surprise me")
    ans = choice_1to5("Choose 1–5: ")
    return {"1":"Male","2":"Female","3":"Non-binary","4":"N/A","5": random.choice(['Male','Female','Non-binary'])}[ans]

def choose_race() -> str:
    print("\nRaces (enter the number). Brief info shown:")
    names = list(RACES.keys())
    for idx, r in enumerate(names, start=1):
        print(f"{idx}. {r} — {RACES[r]}")
    while True:
        s = ask("Race number: ").strip()
        if s.isdigit() and 1 <= int(s) <= len(names):
            return names[int(s)-1]
        print("Please enter a valid race number.")

def choose_class_and_subclass() -> Tuple[str, str]:
    print("\nClasses (enter the number):")
    class_names = list(CLASSES.keys())
    for idx, name in enumerate(class_names, start=1):
        print(f"{idx}. {name}")
    while True:
        s = ask("Class number: ").strip()
        if s.isdigit() and 1 <= int(s) <= len(class_names):
            cls = class_names[int(s)-1]
            break
        print("Enter a valid class number.")
    subs = CLASSES[cls]
    print(f"\nSubclasses for {cls}:")
    for idx, sc in enumerate(subs, start=1):
        print(f"{idx}. {sc}")
    while True:
        s = ask("Subclass number: ").strip()
        if s.isdigit() and 1 <= int(s) <= len(subs):
            return cls, subs[int(s)-1]
        print("Enter a valid subclass number.")

def choose_weapon() -> Tuple[str, str]:
    print("\nPick your weapon:")
    print("{Melee}")
    for i, w in enumerate(MELEE_WEAPONS, start=1):
        stat_display = get_weapon_stat_display(w)
        print(f"{i}. {w} {stat_display}")
    start_ranged = len(MELEE_WEAPONS) + 1
    print("\n{Ranged}")
    for j, w in enumerate(RANGED_WEAPONS, start=start_ranged):
        stat_display = get_weapon_stat_display(w)
        print(f"{j}. {w} {stat_display}")
    total = len(MELEE_WEAPONS) + len(RANGED_WEAPONS)
    while True:
        s = ask("Weapon number: ").strip()
        if s.isdigit() and 1 <= int(s) <= total:
            n = int(s)
            if n <= len(MELEE_WEAPONS):
                base = MELEE_WEAPONS[n-1]
            else:
                base = RANGED_WEAPONS[n - len(MELEE_WEAPONS) - 1]
            return base, "Common"
        print("Enter a valid weapon number.")

def apply_ability_bonuses(character: Character):
    """Apply racial and class bonuses to a character's ability scores."""
    # Get racial bonuses
    racial_bonus = RACIAL_BONUSES.get(character.race, {})
    character.strength += racial_bonus.get("str", 0)
    character.dexterity += racial_bonus.get("dex", 0)
    character.constitution += racial_bonus.get("con", 0)
    character.intelligence += racial_bonus.get("int", 0)
    character.wisdom += racial_bonus.get("wis", 0)
    character.charisma += racial_bonus.get("cha", 0)
    
    # Get class bonuses
    class_bonus = CLASS_BONUSES.get(character.cls, {})
    character.strength += class_bonus.get("str", 0)
    character.dexterity += class_bonus.get("dex", 0)
    character.constitution += class_bonus.get("con", 0)
    character.intelligence += class_bonus.get("int", 0)
    character.wisdom += class_bonus.get("wis", 0)
    character.charisma += class_bonus.get("cha", 0)
    
    # Allow negative ability scores for player customization
    # No minimum enforced - stats can go negative if player chooses

def compute_starting_hp_with_constitution(race: str, cls: str, constitution: int, level: int = 1) -> int:
    """Compute starting HP using direct constitution bonus."""
    hit_die = get_class_hit_die(cls)
    
    # Constitution gives direct HP bonus (no modifier calculation needed)
    con_bonus = constitution
    
    # Starting HP = hit die + constitution bonus + racial toughness + level scaling
    racial_toughness = {'Goliath': 2, 'Dwarf': 2, 'Warforged': 2, 'Tortle': 3, 'Half-Orc': 1, 'Orc': 1}
    racial_frailty = {'Elf': -1, 'Halfling': -1, 'Gnome': -1}
    race_mod = racial_toughness.get(race, 0) + racial_frailty.get(race, 0)
    
    base = hit_die + con_bonus + race_mod + max(0, level-1) + 10  # +10 global survivability boost
    return max(4, base)

def display_character_creation_progress(name="none", race="none", cls="none", subclass="none", level=1, temp_character=None):
    """Display current character creation progress"""
    print("\n" + "="*30)
    print("CHARACTER CREATION PROGRESS")
    print("="*30)
    print(f"🏴 {name}")
    print(f"Race: {race}")
    print(f"Class: {cls}")
    print(f"Subclass: {subclass}")
    print(f"Level: {level}")
    print("="*30)
    
    # Update GUI if active and we have a character to display
    if is_gui_mode() and temp_character:
        # Create temporary game state for GUI update
        from types import SimpleNamespace
        temp_gs = SimpleNamespace()
        temp_gs.players = [temp_character]
        update_gui_stats(temp_gs)

def build_character(slot_index: int) -> Character:
    print(f"\n--- Create Character {slot_index} ---")
    
    # Create temporary character for progressive display
    temp_char = Character(name="none", race="none", cls="none", subclass="none", 
                         gender="Unknown", weapon="Fist", weapon_rarity="Common")
    
    # Show initial character creation progress
    display_character_creation_progress(temp_character=temp_char)
    
    gender = ask_gender()
    temp_char.gender = gender
    
    # Update display with name
    name = ask("Pick a name for your character: ").strip() or f"Hero{slot_index}"
    temp_char.name = name
    display_character_creation_progress(name=name, temp_character=temp_char)
    
    race = choose_race()
    temp_char.race = race
    # Reset stats to base 0 before applying racial bonuses
    temp_char.strength = 0
    temp_char.dexterity = 0  
    temp_char.constitution = 0
    temp_char.intelligence = 0
    temp_char.wisdom = 0
    temp_char.charisma = 0
    apply_ability_bonuses(temp_char)  # Apply racial bonuses
    display_character_creation_progress(name=name, race=race, temp_character=temp_char)
    
    cls, subclass = choose_class_and_subclass()
    temp_char.cls = cls
    temp_char.subclass = subclass
    # Reset and reapply all bonuses (racial + class)
    temp_char.strength = 0
    temp_char.dexterity = 0  
    temp_char.constitution = 0
    temp_char.intelligence = 0
    temp_char.wisdom = 0
    temp_char.charisma = 0
    apply_ability_bonuses(temp_char)  # Apply both racial and class bonuses
    temp_char.attacks = starting_attacks_for_class(cls)
    display_character_creation_progress(name=name, race=race, cls=cls, subclass=subclass, temp_character=temp_char)
    
    weapon, wr = choose_weapon()
    temp_char.weapon = weapon
    temp_char.weapon_rarity = wr
    
    # Add weapon gear to temp character for display
    weapon_damage = generate_weapon_damage(wr, 1)
    temp_char.gear["Weapon"] = Gear(name=weapon, rarity=wr, type="Weapon", level=1, weapon_base=weapon, level_damage=weapon_damage)
    
    # Calculate HP for temp character
    temp_char.max_hp = compute_starting_hp_with_constitution(race, cls, temp_char.constitution, level=1)
    temp_char.hp = temp_char.max_hp
    
    # Add starting gold for display
    starting_gold = random.randint(10, 25)
    temp_char.add_item("Gold", "Common", starting_gold)
    
    # Show final character creation progress with weapon
    print(f"\nWeapon selected: {weapon}")
    display_character_creation_progress(name=name, race=race, cls=cls, subclass=subclass, temp_character=temp_char)
    
    # Create the final character object (same as temp but properly initialized)
    c = Character(name=name, race=race, cls=cls, subclass=subclass, gender=gender,
                  weapon=weapon, weapon_rarity=wr)
    
    # Apply racial and class ability score bonuses
    apply_ability_bonuses(c)
    
    c.attacks = starting_attacks_for_class(cls)
    # Compute starting HP based on race, class, and constitution
    c.max_hp = compute_starting_hp_with_constitution(race, cls, c.constitution, level=1)
    c.hp = c.max_hp
    # Player starts without potions, without armor, and with modest gold (10-25)
    # No starting potions
    # Random starting gold between 10 and 25
    starting_gold = random.randint(10, 25)
    c.add_item("Gold", "Common", starting_gold)
    # gear.name should be the weapon name; rarity stored separately in Gear.rarity
    weapon_damage = generate_weapon_damage(wr, 1)
    c.gear["Weapon"] = Gear(name=weapon, rarity=wr, type="Weapon", level=1, weapon_base=weapon, level_damage=weapon_damage)
    # No armor equipped at character creation
    c.gear["Armor"] = None
    c.armor = 0
    
    # Display character stats
    racial_bonus = RACIAL_BONUSES.get(race, {})
    racial_ability = racial_bonus.get("ability", "No special ability")
    
    print(f"\n{name} created! {race} {cls} ({subclass})")
    print(f"Starting weapon: {weapon}")
    print(f"Attacks: {', '.join(c.attacks)}")
    print(f"Ability Scores - STR: {c.strength}, DEX: {c.dexterity}, CON: {c.constitution}")
    print(f"                INT: {c.intelligence}, WIS: {c.wisdom}, CHA: {c.charisma}")
    print(f"Racial Ability: {racial_ability}")
    print(f"Starting HP: {c.hp}")
    
    # save after character creation
    try:
        save_game(GameState())
    except Exception:
        pass
    return c

def create_creative_npc_build(pc: Optional['Character'], npc_number: int):
    """Create more creative and varied NPC builds with personality-driven choices."""
    
    # Define build archetypes with personality traits
    build_archetypes = {
        "Aggressive": {"classes": ["Fighter", "Barbarian", "Sorcerer"], "stat_focus": ["strength", "constitution", "charisma"]},
        "Tactical": {"classes": ["Wizard", "Artificer", "Paladin"], "stat_focus": ["intelligence", "wisdom", "strength"]},
        "Sneaky": {"classes": ["Rogue", "Ranger", "Monk"], "stat_focus": ["dexterity", "wisdom", "intelligence"]},
        "Supportive": {"classes": ["Cleric", "Druid", "Bard"], "stat_focus": ["wisdom", "charisma", "constitution"]},
        "Balanced": {"classes": ["Monk", "Ranger", "Paladin"], "stat_focus": ["dexterity", "strength", "wisdom"]},
        "Mystical": {"classes": ["Warlock", "Sorcerer", "Druid"], "stat_focus": ["charisma", "wisdom", "constitution"]},
        "Unconventional": {"classes": ["Artificer", "Bard", "Monk"], "stat_focus": ["intelligence", "charisma", "dexterity"]}
    }
    
    # Choose a random personality archetype for this NPC
    archetype_name = random.choice(list(build_archetypes.keys()))
    archetype = build_archetypes[archetype_name]
    
    # Pick class from archetype or complement player if needed
    if pc is not None and random.random() < 0.7:  # 70% chance to complement player
        # More diverse complementary selection
        complement_map = {
            "Fighter": ["Cleric", "Wizard", "Rogue"], "Barbarian": ["Cleric", "Wizard", "Bard"],
            "Paladin": ["Wizard", "Rogue", "Ranger"], "Rogue": ["Paladin", "Cleric", "Fighter"],
            "Ranger": ["Druid", "Wizard", "Cleric"], "Wizard": ["Fighter", "Barbarian", "Paladin"],
            "Sorcerer": ["Fighter", "Cleric", "Monk"], "Warlock": ["Paladin", "Monk", "Ranger"],
            "Cleric": ["Rogue", "Ranger", "Fighter"], "Bard": ["Rogue", "Fighter", "Monk"],
            "Druid": ["Ranger", "Fighter", "Wizard"], "Monk": ["Bard", "Wizard", "Cleric"],
            "Artificer": ["Fighter", "Rogue", "Barbarian"]
        }
        complements = complement_map.get(pc.cls, archetype["classes"])
        target = random.choice(complements)
    else:
        target = random.choice(archetype["classes"])
    
    return target, archetype_name, archetype

def build_npc_party_member(pc: Character, npc_number: int = 1) -> Character:
    # Extended name list to support up to 3 NPCs
    npc_names = [
        ["Aeris","Bram","Cade","Dara","Eryn","Finn","Gale","Hilda","Ivo","Juno"],
        ["Kane","Lyra","Mira","Nora","Orion","Pike","Quinn","Rava","Sage","Tara"],
        ["Ulric","Vale","Wren","Xara","Yael","Zara","Ash","Blake","Cyan","Dawn"]
    ]
    
    # Use creative build system for more interesting NPCs
    target, personality, archetype_data = create_creative_npc_build(pc, npc_number)
    subclass = random.choice(CLASSES[target])
    
    # More diverse weapon selection based on class preference
    class_weapons = {
        "Fighter": ["Sword", "Axe", "Hammer", "Spear", "Mace"],
        "Barbarian": ["Axe", "Hammer", "Club", "Greataxe"],
        "Rogue": ["Dagger", "Shortsword", "Rapier"],
        "Ranger": ["Bow", "Crossbow", "Spear", "Sword"],
        "Wizard": ["Staff", "Wand", "Dagger"],
        "Sorcerer": ["Staff", "Wand", "Quarterstaff"],
        "Warlock": ["Dagger", "Staff", "Wand"],
        "Cleric": ["Mace", "Hammer", "Staff"],
        "Druid": ["Quarterstaff", "Scimitar", "Spear"],
        "Paladin": ["Sword", "Mace", "Hammer"],
        "Monk": ["Quarterstaff", "Unarmed", "Nunchucks"],
        "Bard": ["Rapier", "Shortsword", "Dagger"],
        "Artificer": ["Crossbow", "Hammer", "Dagger"]
    }
    
    preferred_weapons = class_weapons.get(target, list(WEAPON_BASE_DICE.keys()))
    weapon = random.choice(preferred_weapons)
    
    # Select name from appropriate list to ensure unique names
    name_list = npc_names[min(npc_number - 1, len(npc_names) - 1)]
    name = random.choice(name_list)
    
    # More interesting race selection - some races match better with certain personalities
    personality_races = {
        "Aggressive": ["Dragonborn", "Orc", "Half-Orc", "Minotaur", "Leonin", "Lizardfolk"],
        "Tactical": ["Human", "Variant Human", "Githyanki", "Hobgoblin", "Warforged"],
        "Sneaky": ["Halfling", "Gnome", "Tabaxi", "Kenku", "Goblin", "Drow"],
        "Supportive": ["Aasimar", "Firbolg", "Kalashtar", "Centaur", "Loxodon"],
        "Balanced": ["Elf", "Dwarf", "Half-Elf", "Tiefling", "Genasi"],
        "Mystical": ["Tiefling", "Genasi", "Fairy", "Harengon", "Owlin", "Githzerai"],
        "Unconventional": ["Autognome", "Plasmoid", "Thri-kreen", "Grung", "Kobold"]
    }
    
    # 60% chance to pick race that fits personality, 40% chance random
    if random.random() < 0.6 and personality in personality_races:
        preferred_races = personality_races[personality]
        # Filter to only races that exist in RACES dict
        available_preferred = [race for race in preferred_races if race in RACES]
        if available_preferred:
            selected_race = random.choice(available_preferred)
        else:
            selected_race = random.choice(list(RACES.keys()))
    else:
        selected_race = random.choice(list(RACES.keys()))
    
    npc = Character(name=name,
                    race=selected_race, cls=target, subclass=subclass,
                    gender=random.choice(["Male","Female","Non-binary"]), weapon=weapon, weapon_rarity="Common")
    
    # Store personality for smart leveling decisions
    npc.personality = personality
    npc.stat_priorities = archetype_data["stat_focus"]
    
    # Apply ability bonuses to NPC
    apply_ability_bonuses(npc)
    
    # More creative starting attack selection
    npc.attacks = get_creative_starting_attacks(target, personality)
    npc.add_item("Small Health Potion","Common",1)
    weapon_damage = generate_weapon_damage("Common", 1)
    npc.gear["Weapon"] = Gear(name=weapon, rarity="Common", type="Weapon", level=1, weapon_base=weapon, level_damage=weapon_damage)
    npc.gear["Armor"] = Gear(name="Cloth Garb", rarity="Common", type="Armor", level=1)
    npc.armor = armor_bonus_for(npc)
    # NPC HP based on race/class and constitution
    npc.max_hp = compute_starting_hp_with_constitution(npc.race, npc.cls, npc.constitution, level=1)
    npc.hp = npc.max_hp
    npc.is_npc = True  # Mark as NPC for AI control
    print(f"\nNPC #{npc_number} joins your party: {npc.name} — {npc.race} {npc.cls} ({npc.subclass}) [{personality} Build], weapon: {weapon}")
    return npc

def compute_starting_hp(race: str, cls: str, level: int = 1) -> int:
    """Compute a starting max HP using race-based modifiers and class HP dice.
    Simple rules:
    - Each class has a hit die (Fighter d10, Barbarian d12, Rogue d8, Wizard d6, etc.).
    - Starting HP = hit_die + CON-like racial bonus.
    - Racial bonuses: some races give +2 (tough), some -1, default 0.
    """
    # Use the class hit die mapping for starting HP calculation
    hit = get_class_hit_die(cls)

    # Racial toughness modifier (rough approximation)
    tough = { 'Goliath': 2, 'Dwarf': 2, 'Warforged': 2, 'Tortle': 3, 'Half-Orc': 1, 'Orc': 1 }
    frail = { 'Elf': -1, 'Halfling': -1, 'Gnome': -1 }
    race_mod = tough.get(race, 0) + frail.get(race, 0)

    # Starting HP: hit die + race_mod, plus 1 HP per level-1 (simplified progression)
    # Add a global +10 HP to give all classes more starting survivability as requested.
    base = hit + race_mod
    base = max(4, base)
    base += max(0, level-1)  # small per-level bump
    base += 10  # global HP boost for all classes
    return base


def get_class_hit_die(cls: str) -> int:
    """Return the hit die for a class (e.g., Fighter d10 -> 10)."""
    class_hit = {
        'Barbarian': 12, 'Fighter': 10, 'Paladin': 10, 'Ranger': 10,
        'Monk': 8, 'Rogue': 8, 'Bard': 8, 'Cleric': 8, 'Druid': 8, 'Artificer': 8,
        'Wizard': 6, 'Sorcerer': 6, 'Warlock': 6
    }
    return class_hit.get(cls, 8)

def get_creative_starting_attacks(cls: str, personality: str) -> List[str]:
    """Get starting attacks based on class and personality archetype."""
    pool = ATTACK_POOLS.get(cls, [])
    if not pool:
        pool = [f"{cls} Move {i} (1d6)" for i in range(1,26)]
    
    # Filter attacks based on personality preferences
    personality_preferences = {
        "Aggressive": ["Reckless", "Savage", "Rage", "Crush", "Smash", "Strike", "Blow", "Pound", "Chop"],
        "Tactical": ["Precise", "Aimed", "Focus", "Guard", "Counter", "Riposte", "Tactical", "Plan", "Ward"],  
        "Sneaky": ["Sneak", "Stealth", "Shadow", "Silent", "Quick", "Vanish", "Hide", "Ambush", "Slip"],
        "Supportive": ["Shield", "Heal", "Ward", "Buff", "Rally", "Guard", "Protect", "Blessing", "Aid"],
        "Balanced": ["Strike", "Slash", "Thrust", "Block", "Parry", "Attack", "Defense", "Move", "Stance"],
        "Mystical": ["Arcane", "Magic", "Spell", "Enchant", "Mystic", "Element", "Rune", "Sigil", "Aura"],
        "Unconventional": ["Wild", "Chaos", "Random", "Trick", "Surprise", "Unusual", "Creative", "Art", "Dance"]
    }
    
    preferred_keywords = personality_preferences.get(personality, [])
    
    # Try to get attacks that match personality
    preferred_attacks = []
    other_attacks = []
    
    for attack in pool:
        attack_lower = attack.lower()
        if any(keyword.lower() in attack_lower for keyword in preferred_keywords):
            preferred_attacks.append(attack)
        else:
            other_attacks.append(attack)
    
    # Pick 2 attacks, preferring personality matches
    selected = []
    
    if preferred_attacks:
        selected.extend(random.sample(preferred_attacks, min(2, len(preferred_attacks))))
    
    # Fill remaining slots with random attacks
    remaining_needed = 2 - len(selected)
    if remaining_needed > 0:
        available = [a for a in other_attacks if a not in selected]
        if available:
            selected.extend(random.sample(available, min(remaining_needed, len(available))))
    
    # Ensure we have at least 2 attacks
    if len(selected) < 2:
        all_available = [a for a in pool if a not in selected]
        if all_available:
            selected.extend(random.sample(all_available, min(2 - len(selected), len(all_available))))
    
    return selected[:2]

def starting_attacks_for_class(cls: str) -> List[str]:
    # Use the global ATTACK_POOLS generated at module load. Fall back to a generated pool.
    pool = ATTACK_POOLS.get(cls)
    if not pool:
        pool = [f"{cls} Move {i} (1d6)" for i in range(1,26)]
    
    # For variety, give players 3-4 starting attacks to choose from, then they pick 2
    if len(pool) >= 4:
        picks = random.sample(pool, k=4)
    elif len(pool) >= 2:
        picks = random.sample(pool, k=min(3, len(pool)))
    else:
        picks = pool[:2]
    
    return picks[:2]  # Still return 2 for compatibility

def award_xp(player: 'Character', gs: 'GameState', amount: int):
    """Add XP and handle level-up choices where player can pick a new move from their class pool."""
    import random
    player.xp += amount
    # Update GUI after XP gain
    update_gui_stats()
    
    # Level up while XP meets threshold
    while player.xp >= player.xp_to_next and player.level < 20:  # Cap at level 20
        player.xp -= player.xp_to_next
        old_level = player.level
        player.level += 1
        # Increase xp_to_next mildly
        player.xp_to_next = int(player.xp_to_next * 1.5)
        print(f"{player.name} has reached level {player.level}!")

        # Grant HP on level up: flat bonus between 5 and 15
        hp_gain = random.randint(5, 15)
        old_max = getattr(player, 'max_hp', 0)
        old_hp = getattr(player, 'hp', old_max)
        player.max_hp = old_max + hp_gain
        # Heal the player by the HP gained but do not exceed the new max
        player.set_hp(min(player.max_hp, old_hp + hp_gain))
        print(f"Max HP increased by {hp_gain} → {player.max_hp} (current HP {player.hp})")

        # Grant skill points based on level range
        skill_points_gained = get_skill_points_for_level(player.level)
        player.skill_points += skill_points_gained
        if skill_points_gained > 0:
            print(f"Gained {skill_points_gained} skill point(s)! Total: {player.skill_points}")

        # Handle attack learning for both players and NPCs
        if player.is_npc:
            # Auto-learn attack for NPC based on personality
            npc_learn_new_attack(player)
            # Auto-spend skill points for NPCs
            if player.skill_points > 0:
                auto_spend_npc_skill_points(player)
        else:
            # Offer a new move choice from class pool (choose from ALL class moves)
            # Get the full class pool and filter out already known attacks
            full_pool = ATTACK_POOLS.get(player.cls, [])
            candidates = [a for a in full_pool if a not in player.attacks]
            if not candidates:
                print("No new moves available to learn.")
            else:
                # Show ALL available moves from the class, not just a random sample
                print("Choose a new move to learn from your class:")
                print("=" * 50)
                for i, move in enumerate(candidates, start=1):
                    stat_display = get_spell_stat_display(move, player.cls)
                    print(f"{i}) {move} {stat_display}")
                print(f"{len(candidates)+1}) Skip")
                
                while True:
                    choice = ask(f"Choose 1-{len(candidates)+1}: ").strip()
                    if choice.isdigit() and 1 <= int(choice) <= len(candidates):
                        picked = candidates[int(choice)-1]
                        player.attacks.append(picked)
                        print(f"Learned new move: {picked}")
                        break
                    elif choice == str(len(candidates)+1):
                        print("No move learned this level.")
                        break
                    else:
                        print("Invalid choice. Try again.")
        
        save_game(gs)
        
        # Update GUI stats if in GUI mode
        global gui_instance
        if gui_instance:
            gui_instance.update_stats_display(gs)
    
    if player.level >= 20 and player.xp >= player.xp_to_next:
        print(f"{player.name} has reached maximum level (20)!")

def npc_learn_new_attack(npc: 'Character'):
    """NPCs automatically learn new attacks based on their personality, level, and combat style."""
    full_pool = ATTACK_POOLS.get(npc.cls, [])
    candidates = [a for a in full_pool if a not in npc.attacks]
    
    if not candidates:
        print(f"  {npc.name} has learned all available moves for their class.")
        return
    
    # Categorize attacks by power level and type
    basic_attacks = []
    advanced_attacks = []
    ultimate_attacks = []
    utility_attacks = []
    
    for attack in candidates:
        attack_lower = attack.lower()
        # Ultimate attacks (high damage or special effects)
        if any(word in attack_lower for word in ['ultimate', 'devastating', 'fatal', 'final', 'master', '1d12']):
            ultimate_attacks.append(attack)
        # Advanced attacks (mid-high damage)
        elif any(word in attack_lower for word in ['power', 'mighty', 'strong', 'enhanced', '1d10', '1d8']):
            advanced_attacks.append(attack)
        # Utility attacks (buffs, debuffs, special effects)
        elif any(word in attack_lower for word in ['buff', 'heal', 'shield', 'ward', 'enchant', 'utility', 'trap', 'stun']):
            utility_attacks.append(attack)
        # Basic attacks
        else:
            basic_attacks.append(attack)
    
    # Choose attack category based on level and personality
    preferred_category = None
    category_name = ""
    
    if hasattr(npc, 'personality'):
        personality = npc.personality
        level = npc.level
        
        # High-level NPCs prefer more powerful attacks
        if level >= 15 and ultimate_attacks:
            preferred_category = ultimate_attacks
            category_name = "ultimate"
        elif level >= 10 and advanced_attacks:
            preferred_category = advanced_attacks  
            category_name = "advanced"
        elif level >= 5:
            # Mid-level: consider personality for category choice
            if personality in ["Supportive"] and utility_attacks:
                preferred_category = utility_attacks
                category_name = "utility"
            elif personality in ["Tactical"] and (advanced_attacks or utility_attacks):
                preferred_category = random.choice([advanced_attacks, utility_attacks]) if both_exist(advanced_attacks, utility_attacks) else (advanced_attacks or utility_attacks)
                category_name = "tactical"
            elif advanced_attacks:
                preferred_category = advanced_attacks
                category_name = "advanced"
        
        # If no preferred category found, use personality preferences
        if not preferred_category:
            personality_preferences = {
                "Aggressive": ["Reckless", "Savage", "Rage", "Crush", "Smash", "Strike", "Blow", "Pound", "Chop"],
                "Tactical": ["Precise", "Aimed", "Focus", "Guard", "Counter", "Riposte", "Tactical", "Plan", "Ward"],  
                "Sneaky": ["Sneak", "Stealth", "Shadow", "Silent", "Quick", "Vanish", "Hide", "Ambush", "Slip"],
                "Supportive": ["Shield", "Heal", "Ward", "Buff", "Rally", "Guard", "Protect", "Blessing", "Aid"],
                "Balanced": ["Strike", "Slash", "Thrust", "Block", "Parry", "Attack", "Defense", "Move", "Stance"],
                "Mystical": ["Arcane", "Magic", "Spell", "Enchant", "Mystic", "Element", "Rune", "Sigil", "Aura"],
                "Unconventional": ["Wild", "Chaos", "Random", "Trick", "Surprise", "Unusual", "Creative", "Art", "Dance"]
            }
            
            preferred_keywords = personality_preferences.get(personality, [])
            
            # Find attacks that match personality from all candidates
            personality_matches = []
            for attack in candidates:
                attack_lower = attack.lower()
                if any(keyword.lower() in attack_lower for keyword in preferred_keywords):
                    personality_matches.append(attack)
            
            if personality_matches:
                preferred_category = personality_matches
                category_name = f"{personality} style"
    
    # Choose the final attack
    if preferred_category:
        chosen_attack = random.choice(preferred_category)
        print(f"  {npc.name} learns {chosen_attack} ({category_name} technique)")
    else:
        # Fallback to random selection
        chosen_attack = random.choice(candidates)
        print(f"  {npc.name} learns {chosen_attack} (exploring new techniques)")
    
    npc.attacks.append(chosen_attack)

def both_exist(list1, list2):
    """Helper function to check if both lists have items."""
    return len(list1) > 0 and len(list2) > 0

def auto_spend_npc_skill_points(npc: 'Character'):
    """Automatically spend skill points for NPCs based on their personality and class."""
    if npc.skill_points <= 0:
        return
    
    print(f"{npc.name} (NPC) is spending {npc.skill_points} skill points...")
    
    # Use personality-based priorities if available, otherwise fall back to class defaults
    if hasattr(npc, 'personality') and hasattr(npc, 'stat_priorities'):
        personality = npc.personality
        base_priorities = npc.stat_priorities.copy()
        
        # Add talent preferences based on personality
        personality_talent_focus = {
            "Aggressive": ['offense_talent', 'strength', 'constitution'],
            "Tactical": ['defense_talent', 'intelligence', 'wisdom'],
            "Sneaky": ['offense_talent', 'dexterity', 'wisdom'],
            "Supportive": ['defense_talent', 'wisdom', 'charisma'],
            "Balanced": ['offense_talent', 'defense_talent', 'constitution'],
            "Mystical": ['offense_talent', 'charisma', 'intelligence'],
            "Unconventional": ['offense_talent', 'dexterity', 'charisma']
        }
        
        talent_focus = personality_talent_focus.get(personality, ['offense_talent', 'defense_talent'])
        
        # Combine personality priorities with talent focus
        priorities = talent_focus + [stat for stat in base_priorities if stat not in talent_focus]
        print(f"  {npc.name} follows {personality} build priorities: {priorities[:3]}...")
        
    else:
        # Fallback to class-based priorities
        class_priorities = {
            'Fighter': ['strength', 'offense_talent', 'constitution', 'defense_talent', 'dexterity'],
            'Barbarian': ['strength', 'offense_talent', 'constitution', 'defense_talent', 'dexterity'], 
            'Rogue': ['dexterity', 'offense_talent', 'wisdom', 'intelligence'],
            'Ranger': ['dexterity', 'offense_talent', 'wisdom', 'strength'],
            'Wizard': ['intelligence', 'offense_talent', 'wisdom', 'constitution'],
            'Sorcerer': ['charisma', 'offense_talent', 'constitution', 'dexterity'],
            'Warlock': ['charisma', 'offense_talent', 'constitution', 'wisdom'],
            'Cleric': ['wisdom', 'defense_talent', 'constitution', 'strength'],
            'Druid': ['wisdom', 'defense_talent', 'constitution', 'intelligence'],
            'Paladin': ['strength', 'defense_talent', 'charisma', 'constitution'],
            'Monk': ['dexterity', 'offense_talent', 'wisdom', 'constitution'],
            'Bard': ['charisma', 'offense_talent', 'dexterity', 'constitution'],
            'Artificer': ['intelligence', 'offense_talent', 'constitution', 'dexterity']
        }
        priorities = class_priorities.get(npc.cls, ['strength', 'constitution', 'dexterity'])
    
    while npc.skill_points > 0:
        # Cycle through priorities
        spent_any = False
        for stat in priorities:
            if npc.skill_points <= 0:
                break
                
            # Check if stat is already at cap (20)
            if stat in ['offense_talent', 'defense_talent']:
                # Handle talents separately
                talent_name = 'Offense' if stat == 'offense_talent' else 'Defense'
                current_value = npc.talents.get(talent_name, 0)
                if current_value >= 20:
                    continue  # Skip this talent, it's maxed
            else:
                # Handle regular ability scores
                current_value = getattr(npc, stat)
                if current_value >= 20:
                    continue  # Skip this stat, it's maxed
                
            if stat == 'strength':
                npc.strength += 1
                print(f"  {npc.name} increased Strength to {npc.strength}")
            elif stat == 'dexterity':
                npc.dexterity += 1
                print(f"  {npc.name} increased Dexterity to {npc.dexterity}")
            elif stat == 'constitution':
                npc.constitution += 1
                # Direct HP increase: +1 HP per Constitution point
                hp_increase = 1
                npc.max_hp += hp_increase
                npc.hp += hp_increase
                print(f"  {npc.name} increased Constitution to {npc.constitution} (+{hp_increase} HP)")
            elif stat == 'intelligence':
                npc.intelligence += 1
                print(f"  {npc.name} increased Intelligence to {npc.intelligence}")
            elif stat == 'wisdom':
                npc.wisdom += 1
                print(f"  {npc.name} increased Wisdom to {npc.wisdom}")
            elif stat == 'charisma':
                npc.charisma += 1
                print(f"  {npc.name} increased Charisma to {npc.charisma}")
            elif stat == 'offense_talent':
                current_offense = npc.talents.get('Offense', 0)
                if current_offense >= 20:
                    continue  # Skip if maxed, try next stat
                npc.talents['Offense'] = current_offense + 1
                print(f"  {npc.name} increased Offense talent to {npc.talents['Offense']}")
            elif stat == 'defense_talent':
                current_defense = npc.talents.get('Defense', 0)
                if current_defense >= 20:
                    continue  # Skip if maxed, try next stat
                npc.talents['Defense'] = current_defense + 1
                print(f"  {npc.name} increased Defense talent to {npc.talents['Defense']}")
            
            npc.skill_points -= 1
            spent_any = True
            
            # 10% chance for NPCs to make an "impulsive" choice and spend an extra point randomly
            if random.random() < 0.1 and npc.skill_points > 0:
                quirky_stats = ['strength', 'dexterity', 'constitution', 'intelligence', 'wisdom', 'charisma']
                random.shuffle(quirky_stats)
                for quirky_stat in quirky_stats:
                    if getattr(npc, quirky_stat) < 20:
                        setattr(npc, quirky_stat, getattr(npc, quirky_stat) + 1)
                        npc.skill_points -= 1
                        print(f"  {npc.name} impulsively improved {quirky_stat.title()} to {getattr(npc, quirky_stat)} (quirky choice!)")
                        break
                        
            break  # Only spend one point per cycle
        
        # If no stat could be increased (all at cap), break out
        if not spent_any:
            print(f"  {npc.name} has all priority stats at maximum level (20). Remaining skill points: {npc.skill_points}")
            break
    
    # Update GUI after spending skill points
    update_gui_stats()

def get_skill_points_for_level(level: int) -> int:
    """Return skill points gained for reaching a specific level."""
    if 1 <= level <= 5:
        return 2
    elif 6 <= level <= 10:
        return 3
    elif 11 <= level <= 15:
        return 4
    elif 16 <= level <= 20:
        return 5
    else:
        return 0  # No skill points beyond level 20

# ------------- Background -------------

def build_background_story(c: Character, gs: GameState):
    print("1) Raised in a noble household")
    print("2) Grew up in the wild")
    print("3) An orphan surviving in the streets")
    print("4) Raised in a temple")
    print("5) Adopted by mercenaries")
    a = choice_1to5("Choose 1–5: ")
    child = {"1":"a noble upbringing","2":"a feral youth in the wilds","3":"hard-won grit from street survival",
             "4":"quiet years in sacred halls","5":"battlefield lessons from mercenaries"}[a]
    print("\nWho taught you the ways of survival?")
    print("1) A mentor knight")
    print("2) A cunning thief")
    print("3) Your family’s traditions")
    print("4) The wilderness itself")
    print("5) A mysterious stranger")
    b = choice_1to5("Choose 1–5: ")
    mentor = {"1":"a stalwart knight","2":"a quickfingered thief","3":"your family’s strict code",
              "4":"the whispers of the wild","5":"an enigmatic wanderer"}[b]
    print("\nWhat defined your youth?")
    print("1) Poverty")
    print("2) Knowledge")
    print("3) Faith")
    print("4) War")
    print("5) Exploration")
    d = choice_1to5("Choose 1–5: ")
    theme = {"1":"poverty","2":"tireless study","3":"unshakable faith","4":"the scars of war","5":"a thirst for horizons"}[d]
    story = f"{c.name}, a {c.race} {c.cls}, came from {child}, guided by {mentor}. Early years were shaped by {theme}. Now they stride forth, weapon at the ready and purpose in their step."
    c.background_story = story
    print("\n!background — Your story:")
    print(wrap(story))

# ------------- Admin Commands -------------

def handle_admin_command(gs: GameState, cmd: str):
    if cmd == "{Stats}":
        show_stats(gs)
    elif cmd == "!background":
        for p in gs.players:
            if p.background_story:
                print(f"\n[{p.name}]")
                print(wrap(p.background_story))
            else:
                print(f"\n[{p.name}] has no background yet. Choose !background after creation.")
    elif cmd.startswith("[") and cmd.endswith("]"):
        inner = cmd[1:-1].strip().lower()
        if inner in {"easy","hard","impossible"}:
            gs.difficulty = inner
            print(f"Rule changed: difficulty → {inner}")
        elif inner == "shared":
            gs.shared_inventory = True
            print("Rule changed: inventory → shared")
        elif inner == "separate":
            gs.shared_inventory = False
            print("Rule changed: inventory → separate")
        elif inner in {"roll=player","roll=gm"}:
            gs.dice_mode = "PLAYER" if inner.endswith("player") else "GM"
            print(f"Rule changed: dice mode → {gs.dice_mode}")
        elif inner == "gold":
            # CHEAT: Give 9,999,999 gold to first player
            p = gs.players[0]
            ensure_item(p.inventory, "Gold", "Common", 9999999)
            print("*** CHEAT ACTIVATED: 9,999,999 Gold added! ***")
        elif inner == "mythic":
            # CHEAT: Add all mythic items to inventory
            p = gs.players[0]
            mythic_items = [
                # Weapons
                "Godslayer Sword", "Worldbreaker Axe", "Voidrend Dagger", "Starfall Bow",
                "Cosmos Staff", "Infinitude Wand", "Apocalypse Hammer", "Eternity Spear",
                "Dreamweaver Orb", "Timestorm Blade", "Nexus Catalyst", "Omnislash Katana",
                
                # Armor  
                "Titan's Aegis", "Void Dragonscale Mail", "Celestial Robes", "Infinity Plate",
                "Stormweave Cloak", "Astral Guardian Armor", "Phoenix Feathermail", "Quantum Barrier Vest",
                
                # Materials
                "Dragon Scale", "Void Crystal", "Prismatic Core", "Phoenix Ash", 
                "Eternal Ember", "Celestial Pearl", "Starcore Fragment", "Planar Essence",
                "Cosmic Filament", "Ethereal Prism", "Soul Orchid", "Ancient Myrrh",
                "Dragonbloom", "Phoenix Feather", "Everbloom Petal", "Celestial Bark"
            ]
            
            for item in mythic_items:
                ensure_item(p.inventory, item, "Mythic", 5)
            
            print("*** CHEAT ACTIVATED: All Mythic items added to inventory! ***")
            print(f"Added {len(mythic_items)} different Mythic items (5 of each)")
        elif inner == "level":
            # CHEAT: Level up to 20 and max stats
            p = gs.players[0]
            p.level = 20
            p.skill_points = 50  # Give lots of skill points to spend
            p.max_hp = 100
            p.set_hp(100)
            print("*** CHEAT ACTIVATED: Level 20 reached with 50 skill points! ***")
        elif inner == "heal":
            # CHEAT: Full heal all party members
            for p in gs.players:
                p.hp = p.max_hp
            print("*** CHEAT ACTIVATED: Full party heal! ***")
        elif inner == "items":
            # CHEAT: Add useful consumables
            p = gs.players[0]
            consumables = [
                ("Small Health Potion", "Common", 50),
                ("Energy Drink", "Common", 20),
                ("Teleport Scroll", "Rare", 10),
                ("Resurrection Stone", "Epic", 5)
            ]
            for item, rarity, qty in consumables:
                ensure_item(p.inventory, item, rarity, qty)
            print("*** CHEAT ACTIVATED: Useful consumables added! ***")
        elif inner == "cheat":
            # Hidden cheat: quietly level the invoking (first) player once.
            # This is intentionally silent and not listed in help or menus.
            try:
                player = gs.any_player()
            except Exception:
                return
            # Apply a single level-up without interactive prompts
            player.level += 1
            # Advance XP threshold moderately
            player.xp = max(0, player.xp - player.xp_to_next)
            player.xp_to_next = int(player.xp_to_next * 1.5)
            # HP gain: flat 5-15 (same as normal level-up)
            hp_gain = random.randint(5, 15)
            old_max = getattr(player, 'max_hp', 0)
            old_hp = getattr(player, 'hp', old_max)
            player.max_hp = old_max + hp_gain
            player.hp = min(player.max_hp, old_hp + hp_gain)
            # Save silently
            try:
                save_game(gs)
            except Exception:
                pass
        else:
            gs.rules_override_text = inner
            print("Rule note stored (freeform).")

def show_stats(gs: GameState):
    # Update GUI stats display if GUI is active
    global gui_instance
    if gui_instance:
        gui_instance.update_stats_display(gs)
    
    print("\n===== {STATS} =====")
    # Color legend for item rarities
    try:
        legend = (
            f"Rarity: {colorize_item('Common','Common')} Common   "
            f"{colorize_item('Rare','Rare')} Rare   "
            f"{colorize_item('Legendary','Legendary')} Legendary"
        )
        print(legend)
    except Exception:
        # fallback if colorize_item isn't available for some reason
        pass
    for i, p in enumerate(gs.players, start=1):
        gold_amt = p.inventory.get("Gold", {"qty":0})["qty"]
        print(f"\n[{p.name}]")
        # Explicit identity info
        print(f"Race: {p.race}")
        print(f"Class: {p.cls}")
        print(f"Subclass: {p.subclass}")
        print(f"HP {p.hp}/{p.max_hp}")
        print(f"Armor {p.armor}")
        print(f"XP {p.xp}/{p.xp_to_next}")
        print(f"LVL {p.level} (max: 20)")
        print(f"{gold_amt}g")
        
        # Show skill points if available
        if p.skill_points > 0:
            print(f"Skill Points Available: {p.skill_points}")
        
        print("\nAbility Scores:")
        # Show effective stats (base + equipment bonuses)
        eff_str = p.get_effective_strength()
        eff_dex = p.get_effective_dexterity()
        eff_con = p.get_effective_constitution()
        eff_int = p.get_effective_intelligence()
        eff_wis = p.get_effective_wisdom()
        eff_cha = p.get_effective_charisma()
        
        # Show base stats with equipment bonuses if different
        str_display = f"{eff_str}" if eff_str == p.strength else f"{p.strength}+{eff_str-p.strength}={eff_str}"
        dex_display = f"{eff_dex}" if eff_dex == p.dexterity else f"{p.dexterity}+{eff_dex-p.dexterity}={eff_dex}"
        con_display = f"{eff_con}" if eff_con == p.constitution else f"{p.constitution}+{eff_con-p.constitution}={eff_con}"
        int_display = f"{eff_int}" if eff_int == p.intelligence else f"{p.intelligence}+{eff_int-p.intelligence}={eff_int}"
        wis_display = f"{eff_wis}" if eff_wis == p.wisdom else f"{p.wisdom}+{eff_wis-p.wisdom}={eff_wis}"
        cha_display = f"{eff_cha}" if eff_cha == p.charisma else f"{p.charisma}+{eff_cha-p.charisma}={eff_cha}"
        
        print(f"  STR: {str_display} | DEX: {dex_display} | CON: {con_display}")
        print(f"  INT: {int_display} | WIS: {wis_display} | CHA: {cha_display}")
        
        # Show max HP with bonuses
        eff_max_hp = p.get_effective_max_hp()
        if eff_max_hp != p.max_hp:
            print(f"Max HP: {p.max_hp}+{eff_max_hp-p.max_hp}={eff_max_hp}")
        
        # Display racial ability
        racial_bonus = RACIAL_BONUSES.get(p.race, {})
        racial_ability = racial_bonus.get("ability", "No special ability")
        print(f"Racial Ability: {racial_ability}")
        if not p.racial_used:
            print("  [AVAILABLE - Can be used once per battle]")
        else:
            print("  [USED - Resets after battle]")
        print("\nATTACKS")
        if p.attacks:
            for ai, atk in enumerate(p.attacks, start=1):
                stat_display = get_spell_stat_display(atk, p.cls)
                print(f"{ai}) {atk} {stat_display}")
        else:
            print("(none)")
        print("\n⚔️ EQUIPMENT:")
        for slot in ["Weapon","Armor","Necklace","Ring1","Ring2"]:
            g = p.gear.get(slot)
            if g:
                # show colored name instead of textual rarity tag
                colored_name = colorize_item(g.name, g.rarity)
                info = f"{colored_name}"
                if g.type == "Weapon":
                    # Show actual weapon damage (includes level progression) and weapon level
                    if hasattr(g, 'level_damage') and g.level_damage is not None:
                        damage = g.level_damage
                    else:
                        # Fallback to rarity-based damage if no level_damage
                        rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
                        damage = rarity_bonuses.get(g.rarity, 1)
                    
                    weapon_level = getattr(g, 'level', 1)
                    if weapon_level > 1:
                        info += f" Lv.{weapon_level}, +{damage} dmg"
                    else:
                        info += f", +{damage} dmg"
                elif g.type == "Armor":
                    # Show armor stat bonuses
                    if g.stat_bonus:
                        stat_text = ", ".join([f"+{v} {k}" for k, v in g.stat_bonus.items()])
                        info += f" ({stat_text})"
                    else:
                        # Fallback to rarity-based armor bonus if no stat bonus
                        rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
                        bonus = rarity_bonuses.get(g.rarity, 1)
                        info += f", +{bonus} Armor"
                elif g.type == "Jewelry" and g.stat_bonus:
                    # Show jewelry stat bonuses
                    stat_text = ", ".join([f"+{v} {k}" for k, v in g.stat_bonus.items()])
                    info += f" ({stat_text})"
                
                # Display slot with proper names
                display_name = slot
                if slot == "Ring1":
                    display_name = "Ring 1"
                elif slot == "Ring2":
                    display_name = "Ring 2"
                    
                print(f"  {display_name}: {info}")
            else:
                # Display slot with proper names for empty slots too
                display_name = slot
                if slot == "Ring1":
                    display_name = "Ring 1"
                elif slot == "Ring2":
                    display_name = "Ring 2"
                print(f"  {display_name}: None")
        
        # Show weapon special abilities for Legendary/Mythic weapons
        weapon_abilities = get_weapon_special_abilities(p)
        if "Special Abilities:" in weapon_abilities:
            print(f"\n{weapon_abilities}")
        print("\nInventory (sorted Common→Uncommon→Rare→Epic→Legendary→Mythic):")
        items = sorted_items(p.inventory if not gs.shared_inventory or i==1 else gs.players[0].inventory)
        if not items:
            print("  (empty)")
        else:
            for rarity, name, qty in items:
                # print colored item name without a bracketed rarity tag
                print(f"  {format_item(name, rarity)} x{qty}")
    print("====================\n")
    # Talent Trees Menu (spend skill points)
    # If any player has skill points, allow spending.
    for p in gs.players:
        if p.skill_points > 0:
            print(f"\n[{p.name}] You have {p.skill_points} skill point(s). Open Talent Trees?")
            print("1) Yes")
            print("2) No")
            ans = choice_1to5("Choose 1-2: ")
            if ans == "1":
                # Check if all abilities and talents are at max
                offense_max = p.talents.get('Offense', 0) >= 20
                defense_max = p.talents.get('Defense', 0) >= 20
                if (p.strength >= 20 and p.dexterity >= 20 and p.constitution >= 20 and 
                    p.intelligence >= 20 and p.wisdom >= 20 and p.charisma >= 20 and
                    offense_max and defense_max):
                    print("All abilities and talents are already at maximum level (20)! No skill points can be spent.")
                    continue
                    
                while p.skill_points > 0:
                    print(f"\nAbility Score Improvement — {p.skill_points} point(s) available")
                    print("Current Stats (Max: 20):")
                    str_cap = " [MAX]" if p.strength >= 20 else ""
                    dex_cap = " [MAX]" if p.dexterity >= 20 else ""
                    con_cap = " [MAX]" if p.constitution >= 20 else ""
                    int_cap = " [MAX]" if p.intelligence >= 20 else ""
                    wis_cap = " [MAX]" if p.wisdom >= 20 else ""
                    cha_cap = " [MAX]" if p.charisma >= 20 else ""
                    print(f"  STR: {p.strength}{str_cap} | DEX: {p.dexterity}{dex_cap} | CON: {p.constitution}{con_cap}")
                    print(f"  INT: {p.intelligence}{int_cap} | WIS: {p.wisdom}{wis_cap} | CHA: {p.charisma}{cha_cap}")
                    print("\nChoose ability to improve (+1):")
                    str_max = " [MAXED]" if p.strength >= 20 else ""
                    dex_max = " [MAXED]" if p.dexterity >= 20 else ""
                    con_max = " [MAXED]" if p.constitution >= 20 else ""
                    int_max = " [MAXED]" if p.intelligence >= 20 else ""
                    wis_max = " [MAXED]" if p.wisdom >= 20 else ""
                    cha_max = " [MAXED]" if p.charisma >= 20 else ""
                    print(f"1) Strength (STR) - Melee damage, carrying capacity{str_max}")
                    print(f"2) Dexterity (DEX) - Ranged damage, agility, AC{dex_max}") 
                    print(f"3) Constitution (CON) - Hit points, stamina{con_max}")
                    print(f"4) Intelligence (INT) - Spell damage, knowledge{int_max}")
                    print(f"5) Wisdom (WIS) - Loot quality, perception{wis_max}")
                    print(f"6) Charisma (CHA) - Market prices, persuasion{cha_max}")
                    # Show talent levels
                    offense_level = p.talents.get('Offense', 0)
                    defense_level = p.talents.get('Defense', 0)
                    offense_max = " [MAX]" if offense_level >= 20 else ""
                    defense_max = " [MAX]" if defense_level >= 20 else ""
                    print(f"7) Offense Talent (ATK) - Damage bonus (Current: {offense_level}){offense_max}")
                    print(f"8) Defense Talent (DEF) - Damage reduction (Current: {defense_level}){defense_max}")
                    print("9) Back")
                    
                    t = ask("Choose 1-9: ").strip()
                    if t == "1":
                        if p.strength >= 20:
                            print("Strength is already at maximum level (20)!")
                        else:
                            p.strength += 1
                            p.skill_points -= 1
                            print(f"Strength increased to {p.strength}!")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "2":
                        if p.dexterity >= 20:
                            print("Dexterity is already at maximum level (20)!")
                        else:
                            p.dexterity += 1
                            p.skill_points -= 1
                            print(f"Dexterity increased to {p.dexterity}!")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "3":
                        if p.constitution >= 20:
                            print("Constitution is already at maximum level (20)!")
                        else:
                            old_hp = p.max_hp
                            p.constitution += 1
                            # Direct HP increase: +1 HP per Constitution point
                            hp_increase = 1
                            p.max_hp += hp_increase
                            p.set_hp(p.hp + hp_increase)
                            p.skill_points -= 1
                            print(f"Constitution increased to {p.constitution}!")
                            print(f"Max HP increased by {hp_increase}! Now {p.max_hp}")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "4":
                        if p.intelligence >= 20:
                            print("Intelligence is already at maximum level (20)!")
                        else:
                            p.intelligence += 1
                            p.skill_points -= 1
                            print(f"Intelligence increased to {p.intelligence}!")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "5":
                        if p.wisdom >= 20:
                            print("Wisdom is already at maximum level (20)!")
                        else:
                            p.wisdom += 1
                            p.skill_points -= 1
                            print(f"Wisdom increased to {p.wisdom}!")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "6":
                        if p.charisma >= 20:
                            print("Charisma is already at maximum level (20)!")
                        else:
                            p.charisma += 1
                            p.skill_points -= 1
                            print(f"Charisma increased to {p.charisma}!")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "7":
                        # Offense talent upgrade
                        current_offense = p.talents.get('Offense', 0)
                        if current_offense >= 20:
                            print("Offense talent is already at maximum level (20)!")
                        else:
                            p.talents['Offense'] = current_offense + 1
                            p.skill_points -= 1
                            print(f"Offense talent increased to {p.talents['Offense']}! (+1 damage to all attacks)")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "8":
                        # Defense talent upgrade
                        current_defense = p.talents.get('Defense', 0)
                        if current_defense >= 20:
                            print("Defense talent is already at maximum level (20)!")
                        else:
                            p.talents['Defense'] = current_defense + 1
                            p.skill_points -= 1
                            print(f"Defense talent increased to {p.talents['Defense']}! (+1 damage reduction from all attacks)")
                            save_game(gs)
                            update_gui_stats(gs)
                    elif t == "9":
                        break
                    else:
                        print("Invalid choice. Try again.")

    # Equipment Management - Allow switching weapons and armor
    print("\n=== Equipment Management ===")
    for i, p in enumerate(gs.players, start=1):
        print(f"\n[{p.name}] Manage Equipment?")
        print("1) Yes - Manage equipment")
        print("2) No - Skip")
        ans = choice_1to5("Choose 1-2: ")
        if ans == "1":
            manage_player_equipment(gs, p)

# ------------- Equipment Management Functions -------------

def is_weapon_item(item_name: str) -> bool:
    """Check if an item name represents a weapon."""
    weapon_keywords = ["Sword", "Axe", "Bow", "Dagger", "Warhammer", "Rapier", "Glaive", 
                      "Pike", "Maul", "Spear", "Mace", "Staff", "Trident", "Club", "Whip",
                      "Crossbow", "Dart", "Blowgun", "Slingshot", "Blade"]
    return any(keyword in item_name for keyword in weapon_keywords)

def is_armor_item(item_name: str) -> bool:
    """Check if an item name represents armor."""
    armor_keywords = ["Armor", "Chainmail", "Plate", "Scale", "Studded",
                     "Robes", "Garb", "Mail", "Vest", "Breastplate", "Cuirass"]
    # Check if it contains "Leather" and isn't just leather scraps or materials
    if "Leather" in item_name and "Scraps" not in item_name and "Bundle" not in item_name:
        return True
    return any(keyword in item_name for keyword in armor_keywords)

def get_equippable_items(player: Character, item_type: str) -> List[Tuple[str, str]]:
    """Get list of equippable items of given type from player's inventory.
    Returns list of (item_name, rarity) tuples."""
    equippable = []
    for item_name, item_data in player.inventory.items():
        if item_name == "Gold":
            continue
        if item_type == "Weapon" and is_weapon_item(item_name):
            equippable.append((item_name, item_data["rarity"]))
        elif item_type == "Armor" and is_armor_item(item_name):
            equippable.append((item_name, item_data["rarity"]))
    return equippable

def get_equippable_jewelry(player: Character, jewelry_type: str) -> List[Tuple[str, str, Dict[str, int]]]:
    """Get list of equippable jewelry from player's inventory.
    Returns list of (jewelry_name, rarity, stat_bonuses) tuples."""
    equippable = []
    for item_name, item_data in player.inventory.items():
        if item_name == "Gold":
            continue
        if is_jewelry_item(item_name, jewelry_type):
            stats = get_jewelry_stats(item_name, item_data["rarity"])
            equippable.append((item_name, item_data["rarity"], stats))
    return equippable

def is_jewelry_item(item_name: str, jewelry_type: str) -> bool:
    """Check if an item is jewelry of the specified type."""
    for rarity in JEWELRY_ITEMS:
        jewelry_key = "necklaces" if jewelry_type == "Necklace" else "rings"
        for jewelry in JEWELRY_ITEMS[rarity][jewelry_key]:
            if jewelry["name"] == item_name:
                return True
    return False

def get_jewelry_stats(item_name: str, rarity: str, level: int = 1) -> Dict[str, int]:
    """Get stat bonuses for a jewelry item including level bonus.
    Level: +1 to each stat per 4 levels (levels 1-20 give +0 to +5 bonus per stat)
    """
    base_stats = {}
    if rarity in JEWELRY_ITEMS:
        for jewelry_type in ["necklaces", "rings"]:
            for jewelry in JEWELRY_ITEMS[rarity][jewelry_type]:
                if jewelry["name"] == item_name:
                    base_stats = jewelry["stats"].copy()
                    break
    
    # Apply level bonuses (+1 to each stat per 4 levels)
    level_bonus = (level - 1) // 4
    enhanced_stats = {}
    for stat, value in base_stats.items():
        enhanced_stats[stat] = value + level_bonus
    
    return enhanced_stats

def get_armor_stats(item_name: str, rarity: str, level: int = 1) -> Dict[str, int]:
    """Get stat bonuses for an armor item including level bonus.
    Level: +1 to each stat per 4 levels (levels 1-20 give +0 to +5 bonus per stat)
    """
    base_stats = {}
    if rarity in ARMOR_ITEMS:
        for armor in ARMOR_ITEMS[rarity]:
            if armor["name"] == item_name:
                base_stats = armor["stats"].copy()
                break
    
    # Apply level bonuses (+1 to each stat per 4 levels)
    level_bonus = (level - 1) // 4
    enhanced_stats = {}
    for stat, value in base_stats.items():
        enhanced_stats[stat] = value + level_bonus
    
    return enhanced_stats

def apply_jewelry_bonuses(player: Character):
    """Apply stat bonuses from all equipped jewelry."""
    # Note: This is a simple approach. In a more complex system, 
    # you'd track original stats separately to avoid double-application
    pass  # For now, bonuses are handled in display only

def manage_player_equipment(gs: GameState, player: Character):
    """Equipment management interface for a single player."""
    while True:
        print(f"\n=== {player.name}'s Equipment ===")
        
        # Show current equipment
        weapon = player.gear.get("Weapon")
        armor = player.gear.get("Armor")
        necklace = player.gear.get("Necklace")
        ring1 = player.gear.get("Ring1")
        ring2 = player.gear.get("Ring2")
        
        print("Currently Equipped:")
        if weapon:
            total_bonus = weapon_bonus_for(player)
            weapon_info = f"{colorize_item(weapon.name, weapon.rarity)} Lv.{weapon.level} (+{total_bonus} dmg)"
            print(f"  Weapon: {weapon_info}")
        else:
            print("  Weapon: None")
            
        if armor:
            total_bonus = armor_bonus_for(player)
            armor_info = f"{colorize_item(armor.name, armor.rarity)} Lv.{armor.level} (+{total_bonus} Armor)"
            print(f"  Armor: {armor_info}")
        else:
            print("  Armor: None")
            
        if necklace:
            enhanced_stats = get_jewelry_stats(necklace.name, necklace.rarity, necklace.level)
            necklace_info = f"{colorize_item(necklace.name, necklace.rarity)} Lv.{necklace.level}"
            if enhanced_stats:
                stat_text = ", ".join([f"+{v} {k}" for k, v in enhanced_stats.items()])
                necklace_info += f" ({stat_text})"
            print(f"  Necklace: {necklace_info}")
        else:
            print("  Necklace: None")
            
        if ring1:
            enhanced_stats = get_jewelry_stats(ring1.name, ring1.rarity, ring1.level)
            ring1_info = f"{colorize_item(ring1.name, ring1.rarity)} Lv.{ring1.level}"
            if enhanced_stats:
                stat_text = ", ".join([f"+{v} {k}" for k, v in enhanced_stats.items()])
                ring1_info += f" ({stat_text})"
            print(f"  Ring 1: {ring1_info}")
        else:
            print("  Ring 1: None")
            
        if ring2:
            enhanced_stats = get_jewelry_stats(ring2.name, ring2.rarity, ring2.level)
            ring2_info = f"{colorize_item(ring2.name, ring2.rarity)} Lv.{ring2.level}"
            if enhanced_stats:
                stat_text = ", ".join([f"+{v} {k}" for k, v in enhanced_stats.items()])
                ring2_info += f" ({stat_text})"
            print(f"  Ring 2: {ring2_info}")
        else:
            print("  Ring 2: None")
        
        # Show menu options
        print("\nEquipment Options:")
        print("1) Equip/Change Weapon")
        print("2) Equip/Change Armor")
        print("3) Equip/Change Necklace")
        print("4) Equip/Change Ring 1")
        print("5) Equip/Change Ring 2")
        print("6) Unequip Weapon")
        print("7) Unequip Armor")
        print("8) Unequip Necklace")
        print("9) Unequip Ring 1")
        print("10) Unequip Ring 2")
        print("11) Back to Stats")
        
        choice = ask("Choose 1-11: ").strip()
        
        if choice == "1":
            equip_weapon_from_inventory(gs, player)
        elif choice == "2":
            equip_armor_from_inventory(gs, player)
        elif choice == "3":
            equip_jewelry_from_inventory(gs, player, "Necklace")
        elif choice == "4":
            equip_jewelry_from_inventory(gs, player, "Ring1")
        elif choice == "5":
            equip_jewelry_from_inventory(gs, player, "Ring2")
        elif choice == "6":
            unequip_item(gs, player, "Weapon")
        elif choice == "7":
            unequip_item(gs, player, "Armor")
        elif choice == "8":
            unequip_item(gs, player, "Necklace")
        elif choice == "9":
            unequip_item(gs, player, "Ring1")
        elif choice == "10":
            unequip_item(gs, player, "Ring2")
        elif choice == "11":
            break
        else:
            print("Invalid choice. Please choose 1-5.")

def equip_weapon_from_inventory(gs: GameState, player: Character):
    """Allow player to equip a weapon from their inventory."""
    weapons = get_equippable_items(player, "Weapon")
    
    if not weapons:
        print("You have no weapons in your inventory to equip.")
        return
    
    print("\nAvailable Weapons:")
    for i, (weapon_name, rarity) in enumerate(weapons, 1):
        qty = player.inventory[weapon_name]["qty"]
        weapon_level = get_equipment_level(player, weapon_name, default_level=1)
        weapon_info = f"{colorize_item(weapon_name, rarity)} Lv.{weapon_level}"
        
        # Show actual weapon damage (includes level progression)
        weapon_damage = generate_weapon_damage(rarity, weapon_level)
        weapon_info += f" (+{weapon_damage} dmg)"
        
        print(f"{i}) {weapon_info} x{qty}")
    
    print(f"{len(weapons) + 1}) Cancel")
    
    choice = ask(f"Choose weapon to equip (1-{len(weapons) + 1}): ").strip()
    
    try:
        choice_num = int(choice)
        if choice_num == len(weapons) + 1:
            return  # Cancel
        elif 1 <= choice_num <= len(weapons):
            weapon_name, rarity = weapons[choice_num - 1]
            
            # If player already has a weapon equipped, ask if they want to replace it
            current_weapon = player.gear.get("Weapon")
            if current_weapon:
                print(f"You currently have {colorize_item(current_weapon.name, current_weapon.rarity)} equipped.")
                print("1) Replace current weapon (current weapon goes to inventory)")
                print("2) Cancel")
                confirm = ask("Choose 1-2: ").strip()
                if confirm != "1":
                    return
                
                # Add current weapon back to inventory with level preserved
                add_gear_to_inventory(player, current_weapon)
            
            # Get level from inventory BEFORE removing the item (level is locked to this weapon)
            equipment_level = get_equipment_level(player, weapon_name, default_level=1)
            
            # Remove new weapon from inventory
            player.spend_item(weapon_name, 1)
            
            # Equip the new weapon
            weapon_base = weapon_name  # Use the item name as weapon base
            weapon_damage = generate_weapon_damage(rarity, equipment_level)
            new_weapon = Gear(name=weapon_name, rarity=rarity, type="Weapon", level=equipment_level, weapon_base=weapon_base, level_damage=weapon_damage)
            player.equip_gear("Weapon", new_weapon)
            
            print(f"Equipped {colorize_item(weapon_name, rarity)}!")
            
            # Update GUI if available
            update_gui_stats(gs)
            
        else:
            print("Invalid choice.")
    except ValueError:
        print("Invalid choice.")

def equip_armor_from_inventory(gs: GameState, player: Character):
    """Allow player to equip armor from their inventory."""
    armors = get_equippable_items(player, "Armor")
    
    if not armors:
        print("You have no armor in your inventory to equip.")
        return
    
    print("\nAvailable Armor:")
    for i, (armor_name, rarity) in enumerate(armors, 1):
        qty = player.inventory[armor_name]["qty"]
        armor_level = get_equipment_level(player, armor_name, default_level=1)
        armor_info = f"{colorize_item(armor_name, rarity)} Lv.{armor_level}"
        
        # Show armor bonus
        rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
        bonus = rarity_bonuses.get(rarity, 1)
        armor_info += f" (+{armor_level + bonus} Armor)"
        
        print(f"{i}) {armor_info} x{qty}")
    
    print(f"{len(armors) + 1}) Cancel")
    
    choice = ask(f"Choose armor to equip (1-{len(armors) + 1}): ").strip()
    
    try:
        choice_num = int(choice)
        if choice_num == len(armors) + 1:
            return  # Cancel
        elif 1 <= choice_num <= len(armors):
            armor_name, rarity = armors[choice_num - 1]
            
            # If player already has armor equipped, ask if they want to replace it
            current_armor = player.gear.get("Armor")
            if current_armor:
                print(f"You currently have {colorize_item(current_armor.name, current_armor.rarity)} equipped.")
                print("1) Replace current armor (current armor goes to inventory)")
                print("2) Cancel")
                confirm = ask("Choose 1-2: ").strip()
                if confirm != "1":
                    return
                
                # Add current armor back to inventory with level preserved
                add_gear_to_inventory(player, current_armor)
                
                # Update player's armor value (remove old armor bonus)
                rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
                old_bonus = rarity_bonuses.get(current_armor.rarity, 1)
                player.armor = max(0, player.armor - old_bonus)
            
            # Get level from inventory BEFORE removing the item (level is locked to this armor)
            equipment_level = get_equipment_level(player, armor_name, default_level=1)
            
            # Remove new armor from inventory
            player.spend_item(armor_name, 1)
            
            # Equip the new armor
            
            # Get stat bonuses from ARMOR_ITEMS
            armor_stats = {}
            for rarity_name, items in ARMOR_ITEMS.items():
                if rarity_name == rarity:
                    for armor_item in items:
                        if armor_item["name"] == armor_name:
                            armor_stats = armor_item["stats"]
                            break
                    break
            
            new_armor = Gear(name=armor_name, rarity=rarity, type="Armor", level=equipment_level, stat_bonus=armor_stats)
            player.equip_gear("Armor", new_armor)
            
            # Update player's armor value (add new armor bonus)
            rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
            new_bonus = rarity_bonuses.get(rarity, 1)
            player.armor += new_bonus
            
            print(f"Equipped {colorize_item(armor_name, rarity)}! Armor value is now {player.armor}.")
            
            # Update GUI if available
            update_gui_stats(gs)
            
        else:
            print("Invalid choice.")
    except ValueError:
        print("Invalid choice.")

def equip_jewelry_from_inventory(gs: GameState, player: Character, slot: str):
    """Allow player to equip jewelry (necklace or ring) from their inventory."""
    jewelry_type = "Necklace" if slot == "Necklace" else "Ring"
    jewelry_items = get_equippable_jewelry(player, jewelry_type)
    
    if not jewelry_items:
        print(f"You have no {jewelry_type.lower()}s in your inventory to equip.")
        return
    
    print(f"\nAvailable {jewelry_type}s:")
    for i, (jewelry_name, rarity, stats) in enumerate(jewelry_items, 1):
        stat_text = ", ".join([f"+{v} {k}" for k, v in stats.items()]) if stats else "No bonus"
        print(f"{i}) {colorize_item(jewelry_name, rarity)} ({stat_text})")
    
    print(f"{len(jewelry_items) + 1}) Cancel")
    
    choice = ask(f"Choose {jewelry_type.lower()} to equip (1-{len(jewelry_items) + 1}): ").strip()
    
    try:
        choice_num = int(choice)
        if choice_num == len(jewelry_items) + 1:
            return  # Cancel
        elif 1 <= choice_num <= len(jewelry_items):
            jewelry_name, rarity, stats = jewelry_items[choice_num - 1]
            
            # If player already has jewelry equipped in this slot, ask if they want to replace it
            current_jewelry = player.gear.get(slot)
            if current_jewelry:
                print(f"You currently have {colorize_item(current_jewelry.name, current_jewelry.rarity)} equipped.")
                print("1) Replace current jewelry (current jewelry goes to inventory)")
                print("2) Cancel")
                confirm = ask("Choose 1-2: ").strip()
                if confirm != "1":
                    return
                
                # Add current jewelry back to inventory with level preserved
                add_gear_to_inventory(player, current_jewelry)
            
            # Get level from inventory BEFORE removing the item (level is locked to this jewelry)
            equipment_level = get_equipment_level(player, jewelry_name, default_level=1)
            
            # Remove new jewelry from inventory
            player.spend_item(jewelry_name, 1)
            # Equip the new jewelry
            new_jewelry = Gear(
                name=jewelry_name, 
                rarity=rarity, 
                type="Jewelry",
                level=equipment_level,
                jewelry_type=jewelry_type,
                stat_bonus=stats
            )
            player.equip_gear(slot, new_jewelry)
            
            # Apply stat bonuses
            apply_jewelry_bonuses(player)
            
            print(f"Equipped {colorize_item(jewelry_name, rarity)}!")
            
            # Update GUI if available
            update_gui_stats(gs)
            
        else:
            print("Invalid choice.")
    except ValueError:
        print("Invalid choice.")

def unequip_item(gs: GameState, player: Character, slot: str):
    """Unequip an item and put it back in inventory."""
    current_item = player.gear.get(slot)
    
    if not current_item:
        print(f"No {slot.lower()} is currently equipped.")
        return
    
    print(f"Unequip {colorize_item(current_item.name, current_item.rarity)}?")
    print("1) Yes - Unequip (item goes to inventory)")
    print("2) No - Cancel")
    
    confirm = ask("Choose 1-2: ").strip()
    if confirm != "1":
        return
    
    # Add item back to inventory with level preserved
    add_gear_to_inventory(player, current_item)
    
    # Remove from gear slot
    player.gear[slot] = None
    
    # If it's armor, update armor value
    if slot == "Armor":
        rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
        bonus = rarity_bonuses.get(current_item.rarity, 1)
        player.armor = max(0, player.armor - bonus)
        print(f"Unequipped {colorize_item(current_item.name, current_item.rarity)}. Armor value is now {player.armor}.")
    else:
        print(f"Unequipped {colorize_item(current_item.name, current_item.rarity)}.")
    
    # Update GUI if available
    update_gui_stats(gs)

# ------------- Daily Generators (Market, Quests, Blacksmith) -------------

# Market price baselines (rebalanced)
PRICE_BASE = {
    "Consumable":{"Common":60, "Uncommon":100, "Rare":140, "Epic":250, "Legendary":320, "Mythic":500},
    "Material":{"Common":20, "Uncommon":40, "Rare":90, "Epic":180, "Legendary":250, "Mythic":400},
    "Weapon":{"Common":160, "Uncommon":250, "Rare":450, "Epic":800, "Legendary":1200, "Mythic":2000},
    "Armor":{"Common":180, "Uncommon":300, "Rare":520, "Epic":900, "Legendary":1400, "Mythic":2300},
    "Jewelry":{"Common":120, "Uncommon":200, "Rare":350, "Epic":600, "Legendary":1000, "Mythic":1600},
}

# Selling values (rebalanced)
def item_sell_value(name: str, rarity: str) -> int:
    base = {"Common":12, "Uncommon":25, "Rare":50, "Epic":100, "Legendary":200, "Mythic":350}.get(rarity, 12)
    if any(x in name for x in ["Armor","Sword","Axe","Bow","Dagger","Warhammer","Rapier","Glaive","Pike","Maul","Spear","Mace","Staff","Trident","Short Bow","Long Bow"]):
        base *= 3
    return base

MARKET_POOLS = {
    "consumables":[
        ("Small Health Potion","Common","Consumable"), ("Lockpick","Common","Consumable"),
        ("Medium Health Potion","Uncommon","Consumable"), ("Masterwork Lockpick","Uncommon","Consumable"),
        ("Large Health Potion","Rare","Consumable"), ("Enchanted Lockpick","Rare","Consumable"),
        ("Greater Health Potion","Epic","Consumable"), ("Arcane Lockpick","Epic","Consumable"),
        ("Supreme Health Potion","Legendary","Consumable"), ("Legendary Lockpick","Legendary","Consumable")
    ],
    "materials":[
        ("Wood Bundle","Common","Material"), ("Iron Shard","Common","Material"), ("Crude Leather Scraps","Common","Material"),
        ("Brightstone Ore","Uncommon","Material"), ("Dewleaf","Uncommon","Material"), ("Quality Hide","Uncommon","Material"),
        ("Silverleaf","Rare","Material"), ("Obsidian Fragment","Rare","Material"), ("Glowcap Mushroom","Rare","Material"), 
        ("Void Resin","Rare","Material"), ("Moonpetal Herb","Rare","Material"), ("Elder Bark","Rare","Material"),
        ("Voidcrystal Fragment","Epic","Material"), ("Starfall Essence","Epic","Material"), ("Ethereal Bloom","Epic","Material"),
        ("Prismatic Core","Legendary","Material"), ("Dragon Scale","Legendary","Material"), ("Phoenix Feather","Legendary","Material")
    ],
    "weapons":[
        ("Bronze Dagger","Common","Weapon","Dagger"), ("Ranger Short Bow","Common","Weapon","Short Bow"), ("Iron Sword","Common","Weapon","Long Sword"),
        ("Steel Dagger","Uncommon","Weapon","Dagger"), ("Hunter's Bow","Uncommon","Weapon","Short Bow"), ("Quality Sword","Uncommon","Weapon","Long Sword"),
        ("Steel Long Sword","Rare","Weapon","Long Sword"), ("Gale Longbow","Rare","Weapon","Long Bow"), ("Moonlit Rapier","Rare","Weapon","Rapier"),
        ("Enchanted Blade","Epic","Weapon","Long Sword"), ("Astral Bow","Epic","Weapon","Long Bow"), ("Voidtouched Dagger","Epic","Weapon","Dagger"),
        ("Knight Warhammer","Legendary","Weapon","Warhammer"), ("Starbound Bow","Legendary","Weapon","Long Bow"), ("Legendary Rapier","Legendary","Weapon","Rapier")
    ],
    "armor":[],  # Will be populated from ARMOR_ITEMS
    "jewelry":[]  # Will be populated from JEWELRY_ITEMS
}

# Populate armor market from ARMOR_ITEMS structure
for rarity_name, items in ARMOR_ITEMS.items():
    for armor in items:
        # Use rarity-based armor values: Common=1, Uncommon=2, Rare=3, Epic=4, Legendary=5, Mythic=6
        rarity_armor_values = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
        armor_value = rarity_armor_values.get(rarity_name, 1)
        MARKET_POOLS["armor"].append((armor["name"], rarity_name, "Armor", armor_value))

# Populate jewelry market from JEWELRY_ITEMS structure
for rarity_name, jewelry_types in JEWELRY_ITEMS.items():
    for necklace in jewelry_types["necklaces"]:
        MARKET_POOLS["jewelry"].append((necklace["name"], rarity_name, "Jewelry", "Necklace"))
    for ring in jewelry_types["rings"]:
        MARKET_POOLS["jewelry"].append((ring["name"], rarity_name, "Jewelry", "Ring"))

def generate_market_stock(gs: GameState):
    """Generate completely random market stock, excluding mythic rarity."""
    stock = {}
    
    # Define rarities (excluding Mythic)
    rarities = ["Common", "Uncommon", "Rare", "Epic", "Legendary"]
    
    # Generate random weapons (8-12 items)
    weapon_count = random.randint(8, 12)
    all_weapon_types = MELEE_WEAPONS + RANGED_WEAPONS
    for _ in range(weapon_count):
        # Random rarity weighted towards lower tiers
        rarity = random.choices(rarities, weights=[40, 25, 20, 10, 5])[0]
        weapon_type = random.choice(all_weapon_types)
        
        # Generate a random weapon name based on rarity and type
        weapon_prefixes = {
            "Common": ["Iron", "Steel", "Bronze", "Simple", "Basic"],
            "Uncommon": ["Quality", "Fine", "Reinforced", "Sturdy", "Sharp"],
            "Rare": ["Enchanted", "Masterwork", "Superior", "Elite", "Gleaming"],
            "Epic": ["Legendary", "Ancient", "Mythril", "Astral", "Voidforged"],
            "Legendary": ["Divine", "Celestial", "Dragonforged", "Eternal", "Supreme"]
        }
        prefix = random.choice(weapon_prefixes[rarity])
        weapon_name = f"{prefix} {weapon_type}"
        
        price = PRICE_BASE["Weapon"][rarity]
        equipment_level = 1
        base_die = WEAPON_BASE_DICE.get(weapon_type, 6)
        
        stock[weapon_name] = {
            "rarity": rarity, "qty": 1, "price": price, "type": "Weapon", 
            "base": weapon_type, "level": equipment_level
        }
    
    # Generate random armor (6-10 items)
    armor_count = random.randint(6, 10)
    for _ in range(armor_count):
        rarity = random.choices(rarities, weights=[40, 25, 20, 10, 5])[0]
        armor_item = random.choice(ARMOR_ITEMS[rarity])
        
        price = PRICE_BASE["Armor"][rarity]
        equipment_level = 1
        rarity_armor_values = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5}
        armor_value = rarity_armor_values.get(rarity, 1)
        
        stock[armor_item["name"]] = {
            "rarity": rarity, "qty": 1, "price": price, "type": "Armor",
            "armor": armor_value, "level": equipment_level
        }
    
    # Generate random jewelry (4-8 items)
    jewelry_count = random.randint(4, 8)
    for _ in range(jewelry_count):
        rarity = random.choices(rarities, weights=[40, 25, 20, 10, 5])[0]
        jewelry_type = random.choice(["necklaces", "rings"])
        jewelry_item = random.choice(JEWELRY_ITEMS[rarity][jewelry_type])
        
        price = PRICE_BASE["Jewelry"][rarity]
        equipment_level = 1
        
        stock[jewelry_item["name"]] = {
            "rarity": rarity, "qty": 1, "price": price, "type": "Jewelry",
            "jewelry_type": jewelry_type[:-1].capitalize(), "level": equipment_level
        }
    
    # Generate random consumables (5-8 items)
    consumable_names = [
        "Health Potion", "Mana Potion", "Stamina Elixir", "Antidote", "Lockpick Set",
        "Bandages", "Throwing Knife", "Smoke Bomb", "Flash Powder", "Healing Salve"
    ]
    consumable_count = random.randint(5, 8)
    for _ in range(consumable_count):
        rarity = random.choices(rarities, weights=[50, 30, 15, 4, 1])[0]
        
        consumable_prefixes = {
            "Common": ["Small", "Basic", "Simple", "Minor"],
            "Uncommon": ["Medium", "Quality", "Fine", "Enhanced"],
            "Rare": ["Large", "Superior", "Potent", "Greater"],
            "Epic": ["Major", "Masterwork", "Powerful", "Grand"],
            "Legendary": ["Supreme", "Ultimate", "Divine", "Perfect"]
        }
        prefix = random.choice(consumable_prefixes[rarity])
        base_name = random.choice(consumable_names)
        consumable_name = f"{prefix} {base_name}"
        
        price = PRICE_BASE["Consumable"][rarity]
        
        stock[consumable_name] = {
            "rarity": rarity, "qty": random.randint(3, 8), "price": price, "type": "Consumable"
        }
    
    # Generate random materials (6-10 items)
    material_names = [
        "Ore", "Wood", "Leather", "Cloth", "Gemstone", "Metal Ingot",
        "Herb", "Crystal", "Bone", "Scale", "Feather", "Essence"
    ]
    material_count = random.randint(6, 10)
    for _ in range(material_count):
        rarity = random.choices(rarities, weights=[45, 30, 20, 4, 1])[0]
        
        material_prefixes = {
            "Common": ["Crude", "Raw", "Common", "Basic"],
            "Uncommon": ["Quality", "Refined", "Fine", "Processed"],
            "Rare": ["Pure", "Rare", "Precious", "Enchanted"],
            "Epic": ["Exotic", "Mystical", "Ancient", "Powerful"],
            "Legendary": ["Legendary", "Divine", "Celestial", "Ultimate"]
        }
        prefix = random.choice(material_prefixes[rarity])
        base_name = random.choice(material_names)
        material_name = f"{prefix} {base_name}"
        
        price = PRICE_BASE["Material"][rarity]
        
        stock[material_name] = {
            "rarity": rarity, "qty": random.randint(2, 6), "price": price, "type": "Material"
        }
    
    gs.market_stock = stock

QUEST_POOLS = {
    1: [
        {
            'name': 'Lv1: Pest Control',
            'rec': 1,
            'enemies': [
                ('Giant Rat', 18, 1),
                ('Bandit Cutpurse', 15, 1),
            ],
        },
        {
            'name': 'Lv1: Skirmish on the Road',
            'rec': 1,
            'enemies': [
                ('Bandit Cutpurse', 17, 2),
                ('Cave Bat', 13, 2),
            ],
        },
        {
            'name': 'Lv1: Shadows in the Alley',
            'rec': 1,
            'enemies': [
                ('Cave Bat', 15, 2),
                ('Bandit Cutpurse', 14, 1),
            ],
        },
        {
            'name': 'Lv1: Broken Shrine',
            'rec': 1,
            'enemies': [
                ('Giant Rat', 22, 1),
                ('Bandit Cutpurse', 14, 1),
            ],
        },
        {
            'name': 'Lv1: Forest Alarm',
            'rec': 1,
            'enemies': [
                ('Street Thug', 17, 2),
                ('Street Thug', 19, 2),
            ],
        },
        {
            'name': 'Lv1: Howls at Dusk',
            'rec': 1,
            'enemies': [
                ('Cave Bat', 17, 1),
                ('Cave Bat', 14, 2),
            ],
        },
        {
            'name': 'Lv1: Bandit Toll',
            'rec': 1,
            'enemies': [
                ('Giant Rat', 16, 1),
                ('Street Thug', 13, 1),
            ],
        },
        {
            'name': 'Lv1: Fetid Caves',
            'rec': 1,
            'enemies': [
                ('Wild Dog', 15, 1),
                ('Cave Bat', 17, 1),
            ],
        },
        {
            'name': 'Lv1: Night Watch',
            'rec': 1,
            'enemies': [
                ('Cave Bat', 18, 1),
                ('Giant Rat', 22, 2),
            ],
        },
        {
            'name': 'Lv1: Supply Run',
            'rec': 1,
            'enemies': [
                ('Wild Dog', 15, 2),
                ('Street Thug', 14, 1),
            ],
        },
        {
            'name': 'Lv1: Missing Scout',
            'rec': 1,
            'enemies': [
                ('Wild Dog', 13, 1),
                ('Wild Dog', 18, 1),
            ],
        },
        {
            'name': 'Lv1: Troubled Hamlet',
            'rec': 1,
            'enemies': [
                ('Cave Bat', 13, 1),
                ('Wild Dog', 16, 1),
            ],
        },
        {
            'name': 'Lv1: Roadblock',
            'rec': 1,
            'enemies': [
                ('Bandit Cutpurse', 13, 2),
                ('Bandit Cutpurse', 17, 1),
            ],
        },
        {
            'name': 'Lv1: Old Ruins',
            'rec': 1,
            'enemies': [
                ('Wild Dog', 14, 1),
                ('Street Thug', 17, 1),
            ],
        },
        {
            'name': 'Lv1: Lost Caravan',
            'rec': 1,
            'enemies': [
                ('Giant Rat', 21, 2),
                ('Bandit Cutpurse', 17, 1),
            ],
        },
    ],
    2: [
        {
            'name': 'Lv2: Pest Control',
            'rec': 2,
            'enemies': [
                ('Bandit', 20, 1),
                ('Goblin Skirmisher', 19, 2),
            ],
        },
        {
            'name': 'Lv2: Skirmish on the Road',
            'rec': 2,
            'enemies': [
                ('Wolf', 16, 2),
                ('Goblin Scout', 20, 1),
            ],
        },
        {
            'name': 'Lv2: Shadows in the Alley',
            'rec': 2,
            'enemies': [
                ('Goblin Scout', 17, 2),
                ('Bandit', 20, 3),
            ],
        },
        {
            'name': 'Lv2: Broken Shrine',
            'rec': 2,
            'enemies': [
                ('Wolf', 18, 1),
                ('Wolf', 22, 2),
            ],
        },
        {
            'name': 'Lv2: Forest Alarm',
            'rec': 2,
            'enemies': [
                ('Kobold Slinger', 17, 1),
                ('Kobold Slinger', 16, 1),
            ],
        },
        {
            'name': 'Lv2: Howls at Dusk',
            'rec': 2,
            'enemies': [
                ('Wolf', 18, 1),
                ('Wolf', 16, 2),
            ],
        },
        {
            'name': 'Lv2: Bandit Toll',
            'rec': 2,
            'enemies': [
                ('Bandit', 16, 3),
                ('Bandit', 17, 2),
            ],
        },
        {
            'name': 'Lv2: Fetid Caves',
            'rec': 2,
            'enemies': [
                ('Goblin Skirmisher', 18, 2),
                ('Goblin Scout', 16, 3),
            ],
        },
        {
            'name': 'Lv2: Night Watch',
            'rec': 2,
            'enemies': [
                ('Goblin Scout', 21, 2),
                ('Wolf', 22, 3),
            ],
        },
        {
            'name': 'Lv2: Supply Run',
            'rec': 2,
            'enemies': [
                ('Bandit', 20, 2),
                ('Goblin Skirmisher', 19, 3),
            ],
        },
        {
            'name': 'Lv2: Missing Scout',
            'rec': 2,
            'enemies': [
                ('Wolf', 20, 1),
                ('Wolf', 17, 1),
            ],
        },
        {
            'name': 'Lv2: Troubled Hamlet',
            'rec': 2,
            'enemies': [
                ('Goblin Skirmisher', 16, 2),
                ('Wolf', 20, 2),
            ],
        },
        {
            'name': 'Lv2: Roadblock',
            'rec': 2,
            'enemies': [
                ('Bandit', 16, 2),
                ('Wolf', 16, 2),
            ],
        },
        {
            'name': 'Lv2: Old Ruins',
            'rec': 2,
            'enemies': [
                ('Kobold Slinger', 21, 1),
                ('Bandit', 22, 1),
            ],
        },
        {
            'name': 'Lv2: Lost Caravan',
            'rec': 2,
            'enemies': [
                ('Kobold Slinger', 19, 1),
                ('Goblin Skirmisher', 17, 1),
            ],
        },
    ],
    3: [
        {
            'name': 'Lv3: Pest Control',
            'rec': 3,
            'enemies': [
                ('Kobold Trapper', 22, 4),
                ('Kobold Trapper', 19, 3),
            ],
        },
        {
            'name': 'Lv3: Skirmish on the Road',
            'rec': 3,
            'enemies': [
                ('Kobold Trapper', 19, 2),
                ('Bandit Raider', 19, 2),
            ],
        },
        {
            'name': 'Lv3: Shadows in the Alley',
            'rec': 3,
            'enemies': [
                ('Kobold Trapper', 25, 2),
                ('Kobold Trapper', 25, 2),
            ],
        },
        {
            'name': 'Lv3: Broken Shrine',
            'rec': 3,
            'enemies': [
                ('Skeleton', 19, 3),
                ('Kobold Trapper', 25, 3),
            ],
        },
        {
            'name': 'Lv3: Forest Alarm',
            'rec': 3,
            'enemies': [
                ('Goblin Archer', 25, 4),
                ('Dire Wolf', 23, 4),
            ],
        },
        {
            'name': 'Lv3: Howls at Dusk',
            'rec': 3,
            'enemies': [
                ('Goblin Archer', 24, 2),
                ('Dire Wolf', 20, 3),
            ],
        },
        {
            'name': 'Lv3: Bandit Toll',
            'rec': 3,
            'enemies': [
                ('Kobold Trapper', 21, 3),
                ('Dire Wolf', 22, 2),
            ],
        },
        {
            'name': 'Lv3: Fetid Caves',
            'rec': 3,
            'enemies': [
                ('Dire Wolf', 25, 3),
                ('Kobold Trapper', 25, 4),
            ],
        },
        {
            'name': 'Lv3: Night Watch',
            'rec': 3,
            'enemies': [
                ('Skeleton', 24, 3),
                ('Skeleton', 24, 2),
            ],
        },
        {
            'name': 'Lv3: Supply Run',
            'rec': 3,
            'enemies': [
                ('Bandit Raider', 21, 3),
                ('Kobold Trapper', 20, 2),
            ],
        },
        {
            'name': 'Lv3: Missing Scout',
            'rec': 3,
            'enemies': [
                ('Goblin Archer', 22, 4),
                ('Kobold Trapper', 20, 4),
            ],
        },
        {
            'name': 'Lv3: Troubled Hamlet',
            'rec': 3,
            'enemies': [
                ('Bandit Raider', 25, 4),
                ('Goblin Archer', 23, 4),
            ],
        },
        {
            'name': 'Lv3: Roadblock',
            'rec': 3,
            'enemies': [
                ('Skeleton', 19, 4),
                ('Dire Wolf', 23, 2),
            ],
        },
        {
            'name': 'Lv3: Old Ruins',
            'rec': 3,
            'enemies': [
                ('Skeleton', 25, 3),
                ('Kobold Trapper', 21, 3),
            ],
        },
        {
            'name': 'Lv3: Lost Caravan',
            'rec': 3,
            'enemies': [
                ('Goblin Archer', 19, 3),
                ('Dire Wolf', 22, 2),
            ],
        },
    ],
    4: [
        {
            'name': 'Lv4: Pest Control',
            'rec': 4,
            'enemies': [
                ('Bandit Captain', 25, 3),
                ('Ooze', 26, 4),
            ],
        },
        {
            'name': 'Lv4: Skirmish on the Road',
            'rec': 4,
            'enemies': [
                ('Ooze', 23, 3),
                ('Bandit Captain', 22, 4),
            ],
        },
        {
            'name': 'Lv4: Shadows in the Alley',
            'rec': 4,
            'enemies': [
                ('Bandit Captain', 28, 3),
                ('Orc Grunt', 26, 4),
            ],
        },
        {
            'name': 'Lv4: Broken Shrine',
            'rec': 4,
            'enemies': [
                ('Ooze', 24, 3),
                ('Ghoul', 27, 5),
            ],
        },
        {
            'name': 'Lv4: Forest Alarm',
            'rec': 4,
            'enemies': [
                ('Cultist Acolyte', 23, 5),
                ('Ghoul', 28, 3),
            ],
        },
        {
            'name': 'Lv4: Howls at Dusk',
            'rec': 4,
            'enemies': [
                ('Ghoul', 27, 3),
                ('Ghoul', 23, 4),
            ],
        },
        {
            'name': 'Lv4: Bandit Toll',
            'rec': 4,
            'enemies': [
                ('Ooze', 25, 4),
                ('Orc Grunt', 22, 4),
            ],
        },
        {
            'name': 'Lv4: Fetid Caves',
            'rec': 4,
            'enemies': [
                ('Bandit Captain', 26, 4),
                ('Ghoul', 28, 5),
            ],
        },
        {
            'name': 'Lv4: Night Watch',
            'rec': 4,
            'enemies': [
                ('Orc Grunt', 25, 4),
                ('Cultist Acolyte', 28, 4),
            ],
        },
        {
            'name': 'Lv4: Supply Run',
            'rec': 4,
            'enemies': [
                ('Bandit Captain', 26, 4),
                ('Ooze', 27, 4),
            ],
        },
        {
            'name': 'Lv4: Missing Scout',
            'rec': 4,
            'enemies': [
                ('Bandit Captain', 28, 4),
                ('Bandit Captain', 24, 4),
            ],
        },
        {
            'name': 'Lv4: Troubled Hamlet',
            'rec': 4,
            'enemies': [
                ('Cultist Acolyte', 26, 4),
                ('Ooze', 23, 3),
            ],
        },
        {
            'name': 'Lv4: Roadblock',
            'rec': 4,
            'enemies': [
                ('Ghoul', 22, 4),
                ('Orc Grunt', 26, 3),
            ],
        },
        {
            'name': 'Lv4: Old Ruins',
            'rec': 4,
            'enemies': [
                ('Orc Grunt', 28, 4),
                ('Ghoul', 26, 3),
            ],
        },
        {
            'name': 'Lv4: Lost Caravan',
            'rec': 4,
            'enemies': [
                ('Ooze', 27, 3),
                ('Orc Grunt', 28, 4),
            ],
        },
    ],
    5: [
        {
            'name': 'Lv5: Pest Control',
            'rec': 5,
            'enemies': [
                ('Hobgoblin', 25, 6),
                ('Gelatinous Cube', 28, 5),
            ],
        },
        {
            'name': 'Lv5: Skirmish on the Road',
            'rec': 5,
            'enemies': [
                ('Hobgoblin', 29, 6),
                ('Shadow', 29, 4),
            ],
        },
        {
            'name': 'Lv5: Shadows in the Alley',
            'rec': 5,
            'enemies': [
                ('Shadow', 30, 4),
                ('Orc Berserker', 25, 5),
            ],
        },
        {
            'name': 'Lv5: Broken Shrine',
            'rec': 5,
            'enemies': [
                ('Shadow', 30, 4),
                ('Hobgoblin', 29, 6),
            ],
        },
        {
            'name': 'Lv5: Forest Alarm',
            'rec': 5,
            'enemies': [
                ('Warg', 26, 5),
                ('Shadow', 26, 4),
            ],
        },
        {
            'name': 'Lv5: Howls at Dusk',
            'rec': 5,
            'enemies': [
                ('Gelatinous Cube', 27, 5),
                ('Gelatinous Cube', 27, 5),
            ],
        },
        {
            'name': 'Lv5: Bandit Toll',
            'rec': 5,
            'enemies': [
                ('Warg', 31, 4),
                ('Warg', 27, 4),
            ],
        },
        {
            'name': 'Lv5: Fetid Caves',
            'rec': 5,
            'enemies': [
                ('Hobgoblin', 29, 6),
                ('Gelatinous Cube', 29, 5),
            ],
        },
        {
            'name': 'Lv5: Night Watch',
            'rec': 5,
            'enemies': [
                ('Orc Berserker', 30, 5),
                ('Hobgoblin', 26, 6),
            ],
        },
        {
            'name': 'Lv5: Supply Run',
            'rec': 5,
            'enemies': [
                ('Orc Berserker', 31, 6),
                ('Gelatinous Cube', 27, 5),
            ],
        },
        {
            'name': 'Lv5: Missing Scout',
            'rec': 5,
            'enemies': [
                ('Warg', 31, 5),
                ('Hobgoblin', 29, 4),
            ],
        },
        {
            'name': 'Lv5: Troubled Hamlet',
            'rec': 5,
            'enemies': [
                ('Shadow', 27, 6),
                ('Hobgoblin', 30, 5),
            ],
        },
        {
            'name': 'Lv5: Roadblock',
            'rec': 5,
            'enemies': [
                ('Gelatinous Cube', 25, 5),
                ('Shadow', 28, 5),
            ],
        },
        {
            'name': 'Lv5: Old Ruins',
            'rec': 5,
            'enemies': [
                ('Gelatinous Cube', 29, 5),
                ('Shadow', 25, 5),
            ],
        },
        {
            'name': 'Lv5: Lost Caravan',
            'rec': 5,
            'enemies': [
                ('Gelatinous Cube', 30, 4),
                ('Orc Berserker', 27, 6),
            ],
        },
    ],
    6: [
        {
            'name': 'Lv6: Pest Control',
            'rec': 6,
            'enemies': [
                ('Wight', 30, 6),
                ('Wight', 33, 6),
                ('Wight', 29, 7),
            ],
        },
        {
            'name': 'Lv6: Skirmish on the Road',
            'rec': 6,
            'enemies': [
                ('Troll Whelp', 29, 5),
                ('Cult Fanatic', 33, 6),
                ('Troll Whelp', 34, 6),
            ],
        },
        {
            'name': 'Lv6: Shadows in the Alley',
            'rec': 6,
            'enemies': [
                ('Cult Fanatic', 29, 5),
                ('Ogre', 31, 5),
                ('Troll Whelp', 31, 6),
            ],
        },
        {
            'name': 'Lv6: Broken Shrine',
            'rec': 6,
            'enemies': [
                ('Troll Whelp', 28, 6),
                ('Necromancer Adept', 33, 6),
                ('Ogre', 34, 6),
            ],
        },
        {
            'name': 'Lv6: Forest Alarm',
            'rec': 6,
            'enemies': [
                ('Necromancer Adept', 30, 5),
                ('Wight', 30, 6),
                ('Necromancer Adept', 33, 7),
            ],
        },
        {
            'name': 'Lv6: Howls at Dusk',
            'rec': 6,
            'enemies': [
                ('Troll Whelp', 29, 7),
                ('Wight', 30, 5),
                ('Necromancer Adept', 28, 6),
            ],
        },
        {
            'name': 'Lv6: Bandit Toll',
            'rec': 6,
            'enemies': [
                ('Wight', 30, 7),
                ('Ogre', 34, 5),
                ('Troll Whelp', 29, 6),
            ],
        },
        {
            'name': 'Lv6: Fetid Caves',
            'rec': 6,
            'enemies': [
                ('Cult Fanatic', 32, 6),
                ('Cult Fanatic', 28, 5),
                ('Necromancer Adept', 31, 7),
            ],
        },
        {
            'name': 'Lv6: Night Watch',
            'rec': 6,
            'enemies': [
                ('Necromancer Adept', 28, 7),
                ('Cult Fanatic', 31, 6),
                ('Troll Whelp', 34, 6),
            ],
        },
        {
            'name': 'Lv6: Supply Run',
            'rec': 6,
            'enemies': [
                ('Troll Whelp', 31, 6),
                ('Wight', 29, 6),
                ('Troll Whelp', 29, 6),
            ],
        },
        {
            'name': 'Lv6: Missing Scout',
            'rec': 6,
            'enemies': [
                ('Wight', 34, 7),
                ('Wight', 32, 7),
                ('Wight', 31, 5),
            ],
        },
        {
            'name': 'Lv6: Troubled Hamlet',
            'rec': 6,
            'enemies': [
                ('Cult Fanatic', 32, 6),
                ('Ogre', 33, 5),
                ('Ogre', 28, 5),
            ],
        },
        {
            'name': 'Lv6: Roadblock',
            'rec': 6,
            'enemies': [
                ('Necromancer Adept', 30, 5),
                ('Wight', 31, 7),
                ('Ogre', 31, 5),
            ],
        },
        {
            'name': 'Lv6: Old Ruins',
            'rec': 6,
            'enemies': [
                ('Cult Fanatic', 29, 6),
                ('Ogre', 34, 6),
                ('Troll Whelp', 30, 5),
            ],
        },
        {
            'name': 'Lv6: Lost Caravan',
            'rec': 6,
            'enemies': [
                ('Cult Fanatic', 32, 7),
                ('Ogre', 30, 5),
                ('Necromancer Adept', 31, 7),
            ],
        },
    ],
    7: [
        {
            'name': 'Lv7: Pest Control',
            'rec': 7,
            'enemies': [
                ('Ogre Brute', 33, 8),
                ('Ogre Brute', 33, 6),
                ('Ogre Brute', 37, 7),
            ],
        },
        {
            'name': 'Lv7: Skirmish on the Road',
            'rec': 7,
            'enemies': [
                ('Troll', 34, 6),
                ('Elite Hobgoblin', 35, 7),
                ('Elite Hobgoblin', 33, 7),
            ],
        },
        {
            'name': 'Lv7: Shadows in the Alley',
            'rec': 7,
            'enemies': [
                ('Wraithling', 31, 7),
                ('Troll', 31, 8),
                ('Wraithling', 33, 7),
            ],
        },
        {
            'name': 'Lv7: Broken Shrine',
            'rec': 7,
            'enemies': [
                ('Ghast', 36, 8),
                ('Elite Hobgoblin', 35, 6),
                ('Wraithling', 36, 7),
            ],
        },
        {
            'name': 'Lv7: Forest Alarm',
            'rec': 7,
            'enemies': [
                ('Ogre Brute', 35, 7),
                ('Elite Hobgoblin', 35, 7),
                ('Troll', 34, 7),
            ],
        },
        {
            'name': 'Lv7: Howls at Dusk',
            'rec': 7,
            'enemies': [
                ('Ghast', 33, 8),
                ('Elite Hobgoblin', 34, 8),
                ('Wraithling', 33, 6),
            ],
        },
        {
            'name': 'Lv7: Bandit Toll',
            'rec': 7,
            'enemies': [
                ('Elite Hobgoblin', 32, 6),
                ('Troll', 31, 7),
                ('Ogre Brute', 31, 7),
            ],
        },
        {
            'name': 'Lv7: Fetid Caves',
            'rec': 7,
            'enemies': [
                ('Ogre Brute', 34, 7),
                ('Ogre Brute', 34, 7),
                ('Wraithling', 33, 8),
            ],
        },
        {
            'name': 'Lv7: Night Watch',
            'rec': 7,
            'enemies': [
                ('Troll', 33, 8),
                ('Ghast', 31, 6),
                ('Wraithling', 34, 8),
            ],
        },
        {
            'name': 'Lv7: Supply Run',
            'rec': 7,
            'enemies': [
                ('Ogre Brute', 36, 6),
                ('Troll', 32, 8),
                ('Ghast', 35, 6),
            ],
        },
        {
            'name': 'Lv7: Missing Scout',
            'rec': 7,
            'enemies': [
                ('Troll', 33, 7),
                ('Ogre Brute', 35, 6),
                ('Troll', 35, 7),
            ],
        },
        {
            'name': 'Lv7: Troubled Hamlet',
            'rec': 7,
            'enemies': [
                ('Elite Hobgoblin', 34, 6),
                ('Ghast', 37, 7),
                ('Elite Hobgoblin', 36, 7),
            ],
        },
        {
            'name': 'Lv7: Roadblock',
            'rec': 7,
            'enemies': [
                ('Wraithling', 36, 6),
                ('Elite Hobgoblin', 34, 7),
                ('Wraithling', 35, 6),
            ],
        },
        {
            'name': 'Lv7: Old Ruins',
            'rec': 7,
            'enemies': [
                ('Ghast', 35, 6),
                ('Ghast', 35, 7),
                ('Wraithling', 36, 7),
            ],
        },
        {
            'name': 'Lv7: Lost Caravan',
            'rec': 7,
            'enemies': [
                ('Ogre Brute', 32, 6),
                ('Ghast', 31, 8),
                ('Wraithling', 33, 6),
            ],
        },
    ],
    8: [
        {
            'name': 'Lv8: Pest Control',
            'rec': 8,
            'enemies': [
                ('Frost Elemental', 40, 8),
                ('Flame Elemental', 39, 8),
                ('Frost Elemental', 40, 8),
            ],
        },
        {
            'name': 'Lv8: Skirmish on the Road',
            'rec': 8,
            'enemies': [
                ('Cyclops Scout', 38, 8),
                ('Banshee', 39, 7),
                ('Banshee', 36, 7),
            ],
        },
        {
            'name': 'Lv8: Shadows in the Alley',
            'rec': 8,
            'enemies': [
                ('Flame Elemental', 36, 8),
                ('Banshee', 34, 8),
                ('Necromancer', 38, 9),
            ],
        },
        {
            'name': 'Lv8: Broken Shrine',
            'rec': 8,
            'enemies': [
                ('Cyclops Scout', 34, 8),
                ('Frost Elemental', 34, 8),
                ('Flame Elemental', 36, 9),
            ],
        },
        {
            'name': 'Lv8: Forest Alarm',
            'rec': 8,
            'enemies': [
                ('Cyclops Scout', 35, 9),
                ('Flame Elemental', 39, 9),
                ('Banshee', 36, 8),
            ],
        },
        {
            'name': 'Lv8: Howls at Dusk',
            'rec': 8,
            'enemies': [
                ('Necromancer', 38, 7),
                ('Frost Elemental', 39, 7),
                ('Necromancer', 37, 9),
            ],
        },
        {
            'name': 'Lv8: Bandit Toll',
            'rec': 8,
            'enemies': [
                ('Necromancer', 40, 8),
                ('Frost Elemental', 38, 8),
                ('Cyclops Scout', 40, 8),
            ],
        },
        {
            'name': 'Lv8: Fetid Caves',
            'rec': 8,
            'enemies': [
                ('Necromancer', 35, 7),
                ('Flame Elemental', 34, 9),
                ('Frost Elemental', 40, 8),
            ],
        },
        {
            'name': 'Lv8: Night Watch',
            'rec': 8,
            'enemies': [
                ('Banshee', 39, 7),
                ('Banshee', 36, 9),
                ('Banshee', 36, 7),
            ],
        },
        {
            'name': 'Lv8: Supply Run',
            'rec': 8,
            'enemies': [
                ('Necromancer', 34, 7),
                ('Banshee', 39, 8),
                ('Necromancer', 37, 9),
            ],
        },
        {
            'name': 'Lv8: Missing Scout',
            'rec': 8,
            'enemies': [
                ('Necromancer', 37, 9),
                ('Frost Elemental', 34, 9),
                ('Cyclops Scout', 36, 7),
            ],
        },
        {
            'name': 'Lv8: Troubled Hamlet',
            'rec': 8,
            'enemies': [
                ('Cyclops Scout', 34, 9),
                ('Necromancer', 34, 8),
                ('Flame Elemental', 40, 8),
            ],
        },
        {
            'name': 'Lv8: Roadblock',
            'rec': 8,
            'enemies': [
                ('Necromancer', 39, 9),
                ('Cyclops Scout', 36, 8),
                ('Frost Elemental', 35, 7),
            ],
        },
        {
            'name': 'Lv8: Old Ruins',
            'rec': 8,
            'enemies': [
                ('Cyclops Scout', 34, 8),
                ('Banshee', 34, 8),
                ('Cyclops Scout', 36, 8),
            ],
        },
        {
            'name': 'Lv8: Lost Caravan',
            'rec': 8,
            'enemies': [
                ('Cyclops Scout', 35, 7),
                ('Banshee', 38, 8),
                ('Necromancer', 34, 8),
            ],
        },
    ],
    9: [
        {
            'name': 'Lv9: Pest Control',
            'rec': 9,
            'enemies': [
                ('Werewolf', 43, 9),
                ('Werewolf', 43, 9),
                ('Black Knight', 39, 10),
            ],
        },
        {
            'name': 'Lv9: Skirmish on the Road',
            'rec': 9,
            'enemies': [
                ('Black Knight', 40, 9),
                ('Black Knight', 42, 9),
                ('Wraith', 39, 10),
            ],
        },
        {
            'name': 'Lv9: Shadows in the Alley',
            'rec': 9,
            'enemies': [
                ('Hill Giant', 46, 8),
                ('Hill Giant', 44, 9),
                ('Hill Giant', 43, 9),
            ],
        },
        {
            'name': 'Lv9: Broken Shrine',
            'rec': 9,
            'enemies': [
                ('Manticore', 41, 9),
                ('Manticore', 40, 9),
                ('Hill Giant', 43, 9),
            ],
        },
        {
            'name': 'Lv9: Forest Alarm',
            'rec': 9,
            'enemies': [
                ('Wraith', 37, 8),
                ('Hill Giant', 46, 8),
                ('Werewolf', 41, 10),
            ],
        },
        {
            'name': 'Lv9: Howls at Dusk',
            'rec': 9,
            'enemies': [
                ('Hill Giant', 45, 10),
                ('Wraith', 38, 9),
                ('Hill Giant', 43, 9),
            ],
        },
        {
            'name': 'Lv9: Bandit Toll',
            'rec': 9,
            'enemies': [
                ('Black Knight', 39, 10),
                ('Wraith', 37, 10),
                ('Hill Giant', 43, 8),
            ],
        },
        {
            'name': 'Lv9: Fetid Caves',
            'rec': 9,
            'enemies': [
                ('Wraith', 41, 8),
                ('Black Knight', 43, 9),
                ('Black Knight', 43, 10),
            ],
        },
        {
            'name': 'Lv9: Night Watch',
            'rec': 9,
            'enemies': [
                ('Hill Giant', 42, 10),
                ('Black Knight', 37, 10),
                ('Black Knight', 43, 9),
            ],
        },
        {
            'name': 'Lv9: Supply Run',
            'rec': 9,
            'enemies': [
                ('Werewolf', 42, 10),
                ('Black Knight', 40, 9),
                ('Black Knight', 37, 9),
            ],
        },
        {
            'name': 'Lv9: Missing Scout',
            'rec': 9,
            'enemies': [
                ('Wraith', 39, 10),
                ('Werewolf', 41, 9),
                ('Manticore', 39, 10),
            ],
        },
        {
            'name': 'Lv9: Troubled Hamlet',
            'rec': 9,
            'enemies': [
                ('Werewolf', 41, 10),
                ('Werewolf', 37, 9),
                ('Wraith', 42, 8),
            ],
        },
        {
            'name': 'Lv9: Roadblock',
            'rec': 9,
            'enemies': [
                ('Werewolf', 42, 10),
                ('Hill Giant', 44, 9),
                ('Black Knight', 42, 10),
            ],
        },
        {
            'name': 'Lv9: Old Ruins',
            'rec': 9,
            'enemies': [
                ('Wraith', 40, 10),
                ('Hill Giant', 45, 9),
                ('Werewolf', 43, 10),
            ],
        },
        {
            'name': 'Lv9: Lost Caravan',
            'rec': 9,
            'enemies': [
                ('Wraith', 43, 10),
                ('Manticore', 39, 10),
                ('Black Knight', 42, 9),
            ],
        },
    ],
    10: [
        {
            'name': 'Lv10: Pest Control',
            'rec': 10,
            'enemies': [
                ('Oni', 40, 11),
                ('Oni', 43, 9),
                ('Vampire Thrall', 41, 11),
            ],
        },
        {
            'name': 'Lv10: Skirmish on the Road',
            'rec': 10,
            'enemies': [
                ('Vampire Thrall', 42, 11),
                ('Stone Golem', 43, 11),
                ('Medusa', 40, 10),
            ],
        },
        {
            'name': 'Lv10: Shadows in the Alley',
            'rec': 10,
            'enemies': [
                ('Stone Golem', 44, 10),
                ('Medusa', 41, 10),
                ('Medusa', 46, 11),
            ],
        },
        {
            'name': 'Lv10: Broken Shrine',
            'rec': 10,
            'enemies': [
                ('Medusa', 40, 9),
                ('Specter', 43, 9),
                ('Specter', 43, 10),
            ],
        },
        {
            'name': 'Lv10: Forest Alarm',
            'rec': 10,
            'enemies': [
                ('Specter', 41, 10),
                ('Medusa', 44, 10),
                ('Oni', 40, 10),
            ],
        },
        {
            'name': 'Lv10: Howls at Dusk',
            'rec': 10,
            'enemies': [
                ('Vampire Thrall', 46, 11),
                ('Specter', 45, 11),
                ('Specter', 40, 10),
            ],
        },
        {
            'name': 'Lv10: Bandit Toll',
            'rec': 10,
            'enemies': [
                ('Stone Golem', 44, 11),
                ('Medusa', 41, 10),
                ('Stone Golem', 49, 10),
            ],
        },
        {
            'name': 'Lv10: Fetid Caves',
            'rec': 10,
            'enemies': [
                ('Stone Golem', 44, 10),
                ('Oni', 41, 11),
                ('Stone Golem', 47, 10),
            ],
        },
        {
            'name': 'Lv10: Night Watch',
            'rec': 10,
            'enemies': [
                ('Vampire Thrall', 41, 10),
                ('Specter', 43, 10),
                ('Vampire Thrall', 44, 11),
            ],
        },
        {
            'name': 'Lv10: Supply Run',
            'rec': 10,
            'enemies': [
                ('Specter', 45, 10),
                ('Stone Golem', 48, 10),
                ('Stone Golem', 48, 9),
            ],
        },
        {
            'name': 'Lv10: Missing Scout',
            'rec': 10,
            'enemies': [
                ('Oni', 42, 9),
                ('Medusa', 40, 10),
                ('Specter', 41, 9),
            ],
        },
        {
            'name': 'Lv10: Troubled Hamlet',
            'rec': 10,
            'enemies': [
                ('Specter', 43, 9),
                ('Vampire Thrall', 42, 11),
                ('Stone Golem', 44, 10),
            ],
        },
        {
            'name': 'Lv10: Roadblock',
            'rec': 10,
            'enemies': [
                ('Vampire Thrall', 41, 9),
                ('Vampire Thrall', 42, 10),
                ('Oni', 42, 10),
            ],
        },
        {
            'name': 'Lv10: Old Ruins',
            'rec': 10,
            'enemies': [
                ('Vampire Thrall', 40, 10),
                ('Stone Golem', 49, 9),
                ('Vampire Thrall', 41, 10),
            ],
        },
        {
            'name': 'Lv10: Lost Caravan',
            'rec': 10,
            'enemies': [
                ('Oni', 42, 10),
                ('Oni', 40, 10),
                ('Medusa', 42, 9),
            ],
        },
    ],
    11: [
        {
            'name': 'Lv11: Pest Control',
            'rec': 11,
            'enemies': [
                ('Bone Naga', 49, 11),
                ('Dread Knight', 47, 12),
                ('Bone Naga', 45, 12),
            ],
        },
        {
            'name': 'Lv11: Skirmish on the Road',
            'rec': 11,
            'enemies': [
                ('Wyvern', 49, 10),
                ('Vampire', 45, 11),
                ('Storm Elemental', 48, 10),
            ],
        },
        {
            'name': 'Lv11: Shadows in the Alley',
            'rec': 11,
            'enemies': [
                ('Vampire', 43, 11),
                ('Vampire', 46, 11),
                ('Vampire', 44, 11),
            ],
        },
        {
            'name': 'Lv11: Broken Shrine',
            'rec': 11,
            'enemies': [
                ('Storm Elemental', 47, 11),
                ('Bone Naga', 48, 12),
                ('Wyvern', 45, 11),
            ],
        },
        {
            'name': 'Lv11: Forest Alarm',
            'rec': 11,
            'enemies': [
                ('Vampire', 43, 12),
                ('Dread Knight', 46, 11),
                ('Vampire', 49, 10),
            ],
        },
        {
            'name': 'Lv11: Howls at Dusk',
            'rec': 11,
            'enemies': [
                ('Dread Knight', 48, 12),
                ('Vampire', 45, 11),
                ('Vampire', 43, 10),
            ],
        },
        {
            'name': 'Lv11: Bandit Toll',
            'rec': 11,
            'enemies': [
                ('Wyvern', 49, 10),
                ('Dread Knight', 46, 11),
                ('Storm Elemental', 44, 10),
            ],
        },
        {
            'name': 'Lv11: Fetid Caves',
            'rec': 11,
            'enemies': [
                ('Dread Knight', 46, 11),
                ('Vampire', 44, 11),
                ('Storm Elemental', 48, 11),
            ],
        },
        {
            'name': 'Lv11: Night Watch',
            'rec': 11,
            'enemies': [
                ('Dread Knight', 44, 12),
                ('Storm Elemental', 44, 12),
                ('Vampire', 47, 11),
            ],
        },
        {
            'name': 'Lv11: Supply Run',
            'rec': 11,
            'enemies': [
                ('Wyvern', 48, 12),
                ('Wyvern', 46, 12),
                ('Wyvern', 45, 11),
            ],
        },
        {
            'name': 'Lv11: Missing Scout',
            'rec': 11,
            'enemies': [
                ('Dread Knight', 44, 12),
                ('Bone Naga', 44, 11),
                ('Vampire', 44, 12),
            ],
        },
        {
            'name': 'Lv11: Troubled Hamlet',
            'rec': 11,
            'enemies': [
                ('Dread Knight', 46, 11),
                ('Vampire', 49, 11),
                ('Bone Naga', 45, 11),
            ],
        },
        {
            'name': 'Lv11: Roadblock',
            'rec': 11,
            'enemies': [
                ('Vampire', 45, 12),
                ('Storm Elemental', 48, 12),
                ('Wyvern', 49, 10),
            ],
        },
        {
            'name': 'Lv11: Old Ruins',
            'rec': 11,
            'enemies': [
                ('Vampire', 47, 10),
                ('Bone Naga', 49, 12),
                ('Storm Elemental', 45, 11),
            ],
        },
        {
            'name': 'Lv11: Lost Caravan',
            'rec': 11,
            'enemies': [
                ('Storm Elemental', 47, 12),
                ('Storm Elemental', 47, 11),
                ('Vampire', 49, 11),
            ],
        },
    ],
    12: [
        {
            'name': 'Lv12: Pest Control',
            'rec': 12,
            'enemies': [
                ('Djinn Marauder', 49, 12),
                ('Necromancer Lord', 49, 13),
                ('Djinn Marauder', 49, 12),
                ('Fallen Paladin', 51, 13),
            ],
        },
        {
            'name': 'Lv12: Skirmish on the Road',
            'rec': 12,
            'enemies': [
                ('Djinn Marauder', 51, 12),
                ('Hydra Spawn', 49, 13),
                ('Fallen Paladin', 46, 12),
            ],
        },
        {
            'name': 'Lv12: Shadows in the Alley',
            'rec': 12,
            'enemies': [
                ('Fallen Paladin', 48, 13),
                ('Efreet Outrider', 50, 12),
                ('Hydra Spawn', 51, 12),
            ],
        },
        {
            'name': 'Lv12: Broken Shrine',
            'rec': 12,
            'enemies': [
                ('Efreet Outrider', 49, 11),
                ('Necromancer Lord', 51, 11),
                ('Efreet Outrider', 48, 11),
                ('Djinn Marauder', 51, 11),
            ],
        },
        {
            'name': 'Lv12: Forest Alarm',
            'rec': 12,
            'enemies': [
                ('Djinn Marauder', 51, 12),
                ('Necromancer Lord', 47, 11),
                ('Djinn Marauder', 49, 13),
            ],
        },
        {
            'name': 'Lv12: Howls at Dusk',
            'rec': 12,
            'enemies': [
                ('Fallen Paladin', 47, 13),
                ('Djinn Marauder', 47, 11),
                ('Necromancer Lord', 50, 12),
            ],
        },
        {
            'name': 'Lv12: Bandit Toll',
            'rec': 12,
            'enemies': [
                ('Efreet Outrider', 49, 13),
                ('Necromancer Lord', 49, 12),
                ('Fallen Paladin', 46, 13),
                ('Necromancer Lord', 48, 12),
            ],
        },
        {
            'name': 'Lv12: Fetid Caves',
            'rec': 12,
            'enemies': [
                ('Efreet Outrider', 49, 12),
                ('Hydra Spawn', 46, 13),
                ('Djinn Marauder', 50, 13),
            ],
        },
        {
            'name': 'Lv12: Night Watch',
            'rec': 12,
            'enemies': [
                ('Djinn Marauder', 52, 13),
                ('Fallen Paladin', 48, 12),
                ('Efreet Outrider', 48, 11),
            ],
        },
        {
            'name': 'Lv12: Supply Run',
            'rec': 12,
            'enemies': [
                ('Hydra Spawn', 50, 12),
                ('Necromancer Lord', 49, 13),
                ('Necromancer Lord', 47, 13),
                ('Efreet Outrider', 48, 13),
            ],
        },
        {
            'name': 'Lv12: Missing Scout',
            'rec': 12,
            'enemies': [
                ('Necromancer Lord', 52, 11),
                ('Djinn Marauder', 50, 12),
                ('Necromancer Lord', 52, 12),
            ],
        },
        {
            'name': 'Lv12: Troubled Hamlet',
            'rec': 12,
            'enemies': [
                ('Fallen Paladin', 51, 12),
                ('Necromancer Lord', 48, 12),
                ('Djinn Marauder', 52, 12),
            ],
        },
        {
            'name': 'Lv12: Roadblock',
            'rec': 12,
            'enemies': [
                ('Efreet Outrider', 46, 13),
                ('Hydra Spawn', 47, 11),
                ('Djinn Marauder', 47, 12),
                ('Fallen Paladin', 48, 12),
            ],
        },
        {
            'name': 'Lv12: Old Ruins',
            'rec': 12,
            'enemies': [
                ('Djinn Marauder', 47, 12),
                ('Efreet Outrider', 48, 12),
                ('Djinn Marauder', 52, 13),
            ],
        },
        {
            'name': 'Lv12: Lost Caravan',
            'rec': 12,
            'enemies': [
                ('Efreet Outrider', 50, 11),
                ('Fallen Paladin', 52, 11),
                ('Hydra Spawn', 46, 12),
            ],
        },
    ],
    13: [
        {
            'name': 'Lv13: Pest Control',
            'rec': 13,
            'enemies': [
                ('Ancient Wraith', 50, 13),
                ('Blood Knight', 55, 12),
                ('Archmage’s Sentinel', 51, 12),
                ('Blood Knight', 54, 14),
            ],
        },
        {
            'name': 'Lv13: Skirmish on the Road',
            'rec': 13,
            'enemies': [
                ('Lamia Matriarch', 52, 14),
                ('Lamia Matriarch', 52, 13),
                ('Fomorian', 53, 12),
            ],
        },
        {
            'name': 'Lv13: Shadows in the Alley',
            'rec': 13,
            'enemies': [
                ('Blood Knight', 49, 13),
                ('Lamia Matriarch', 54, 12),
                ('Lamia Matriarch', 52, 13),
            ],
        },
        {
            'name': 'Lv13: Broken Shrine',
            'rec': 13,
            'enemies': [
                ('Ancient Wraith', 52, 13),
                ('Ancient Wraith', 53, 14),
                ('Archmage’s Sentinel', 50, 13),
                ('Fomorian', 50, 13),
            ],
        },
        {
            'name': 'Lv13: Forest Alarm',
            'rec': 13,
            'enemies': [
                ('Blood Knight', 55, 12),
                ('Ancient Wraith', 55, 14),
                ('Blood Knight', 51, 13),
            ],
        },
        {
            'name': 'Lv13: Howls at Dusk',
            'rec': 13,
            'enemies': [
                ('Lamia Matriarch', 50, 13),
                ('Fomorian', 50, 13),
                ('Archmage’s Sentinel', 51, 13),
            ],
        },
        {
            'name': 'Lv13: Bandit Toll',
            'rec': 13,
            'enemies': [
                ('Fomorian', 50, 13),
                ('Archmage’s Sentinel', 55, 14),
                ('Fomorian', 53, 12),
                ('Fomorian', 55, 12),
            ],
        },
        {
            'name': 'Lv13: Fetid Caves',
            'rec': 13,
            'enemies': [
                ('Blood Knight', 49, 13),
                ('Blood Knight', 51, 13),
                ('Archmage’s Sentinel', 49, 14),
            ],
        },
        {
            'name': 'Lv13: Night Watch',
            'rec': 13,
            'enemies': [
                ('Fomorian', 52, 14),
                ('Ancient Wraith', 52, 13),
                ('Lamia Matriarch', 51, 12),
            ],
        },
        {
            'name': 'Lv13: Supply Run',
            'rec': 13,
            'enemies': [
                ('Blood Knight', 50, 14),
                ('Lamia Matriarch', 52, 14),
                ('Lamia Matriarch', 50, 13),
                ('Ancient Wraith', 50, 13),
            ],
        },
        {
            'name': 'Lv13: Missing Scout',
            'rec': 13,
            'enemies': [
                ('Fomorian', 51, 13),
                ('Lamia Matriarch', 54, 12),
                ('Ancient Wraith', 51, 13),
            ],
        },
        {
            'name': 'Lv13: Troubled Hamlet',
            'rec': 13,
            'enemies': [
                ('Fomorian', 51, 14),
                ('Lamia Matriarch', 51, 14),
                ('Blood Knight', 54, 14),
            ],
        },
        {
            'name': 'Lv13: Roadblock',
            'rec': 13,
            'enemies': [
                ('Archmage’s Sentinel', 54, 13),
                ('Archmage’s Sentinel', 53, 13),
                ('Blood Knight', 52, 14),
                ('Ancient Wraith', 54, 12),
            ],
        },
        {
            'name': 'Lv13: Old Ruins',
            'rec': 13,
            'enemies': [
                ('Lamia Matriarch', 49, 13),
                ('Archmage’s Sentinel', 52, 13),
                ('Fomorian', 49, 14),
            ],
        },
        {
            'name': 'Lv13: Lost Caravan',
            'rec': 13,
            'enemies': [
                ('Archmage’s Sentinel', 51, 13),
                ('Lamia Matriarch', 49, 13),
                ('Fomorian', 55, 14),
            ],
        },
    ],
    14: [
        {
            'name': 'Lv14: Pest Control',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 55, 15),
                ('Storm Giant', 57, 15),
                ('Beholderkin', 52, 14),
                ('Storm Giant', 55, 14),
            ],
        },
        {
            'name': 'Lv14: Skirmish on the Road',
            'rec': 14,
            'enemies': [
                ('Ice Devil', 56, 14),
                ('Roc', 58, 14),
                ('Roc', 56, 14),
            ],
        },
        {
            'name': 'Lv14: Shadows in the Alley',
            'rec': 14,
            'enemies': [
                ('Warlock Champion', 57, 13),
                ('Beholderkin', 55, 14),
                ('Beholderkin', 52, 14),
            ],
        },
        {
            'name': 'Lv14: Broken Shrine',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 56, 15),
                ('Beholderkin', 57, 15),
                ('Beholderkin', 57, 13),
                ('Beholderkin', 56, 14),
            ],
        },
        {
            'name': 'Lv14: Forest Alarm',
            'rec': 14,
            'enemies': [
                ('Beholderkin', 53, 14),
                ('Storm Giant', 58, 14),
                ('Roc', 57, 13),
            ],
        },
        {
            'name': 'Lv14: Howls at Dusk',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 57, 13),
                ('Storm Giant', 60, 13),
                ('Storm Giant', 59, 13),
            ],
        },
        {
            'name': 'Lv14: Bandit Toll',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 58, 15),
                ('Ice Devil', 55, 14),
                ('Beholderkin', 56, 15),
                ('Storm Giant', 58, 13),
            ],
        },
        {
            'name': 'Lv14: Fetid Caves',
            'rec': 14,
            'enemies': [
                ('Beholderkin', 53, 14),
                ('Warlock Champion', 53, 13),
                ('Beholderkin', 54, 14),
            ],
        },
        {
            'name': 'Lv14: Night Watch',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 57, 15),
                ('Roc', 53, 13),
                ('Storm Giant', 61, 14),
            ],
        },
        {
            'name': 'Lv14: Supply Run',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 56, 13),
                ('Roc', 56, 14),
                ('Storm Giant', 61, 15),
                ('Beholderkin', 57, 13),
            ],
        },
        {
            'name': 'Lv14: Missing Scout',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 58, 14),
                ('Storm Giant', 56, 13),
                ('Warlock Champion', 53, 14),
            ],
        },
        {
            'name': 'Lv14: Troubled Hamlet',
            'rec': 14,
            'enemies': [
                ('Storm Giant', 59, 14),
                ('Storm Giant', 60, 13),
                ('Roc', 52, 15),
            ],
        },
        {
            'name': 'Lv14: Roadblock',
            'rec': 14,
            'enemies': [
                ('Ice Devil', 52, 14),
                ('Roc', 54, 14),
                ('Storm Giant', 61, 13),
                ('Warlock Champion', 57, 14),
            ],
        },
        {
            'name': 'Lv14: Old Ruins',
            'rec': 14,
            'enemies': [
                ('Beholderkin', 56, 13),
                ('Ice Devil', 53, 14),
                ('Storm Giant', 55, 14),
            ],
        },
        {
            'name': 'Lv14: Lost Caravan',
            'rec': 14,
            'enemies': [
                ('Warlock Champion', 57, 15),
                ('Roc', 53, 14),
                ('Ice Devil', 52, 13),
            ],
        },
    ],
    15: [
        {
            'name': 'Lv15: Pest Control',
            'rec': 15,
            'enemies': [
                ('Adult Wyvern', 57, 14),
                ('Vampire Lord', 59, 15),
                ('Lich Acolyte', 57, 16),
                ('Lich Acolyte', 55, 15),
            ],
        },
        {
            'name': 'Lv15: Skirmish on the Road',
            'rec': 15,
            'enemies': [
                ('Adamantine Golem', 62, 15),
                ('Lich Acolyte', 58, 14),
                ('Adamantine Golem', 63, 16),
            ],
        },
        {
            'name': 'Lv15: Shadows in the Alley',
            'rec': 15,
            'enemies': [
                ('Adamantine Golem', 60, 15),
                ('Adamantine Golem', 59, 15),
                ('Lich Acolyte', 59, 15),
            ],
        },
        {
            'name': 'Lv15: Broken Shrine',
            'rec': 15,
            'enemies': [
                ('Adamantine Golem', 61, 15),
                ('Adamantine Golem', 61, 15),
                ('Adamantine Golem', 62, 15),
                ('Vampire Lord', 61, 15),
            ],
        },
        {
            'name': 'Lv15: Forest Alarm',
            'rec': 15,
            'enemies': [
                ('Lich Acolyte', 60, 15),
                ('Lich Acolyte', 58, 14),
                ('Lich Acolyte', 58, 14),
            ],
        },
        {
            'name': 'Lv15: Howls at Dusk',
            'rec': 15,
            'enemies': [
                ('Lich Acolyte', 55, 15),
                ('Lich Acolyte', 59, 14),
                ('Lich Acolyte', 59, 14),
            ],
        },
        {
            'name': 'Lv15: Bandit Toll',
            'rec': 15,
            'enemies': [
                ('Abyssal Guardian', 55, 15),
                ('Abyssal Guardian', 57, 15),
                ('Adamantine Golem', 63, 15),
                ('Adult Wyvern', 58, 15),
            ],
        },
        {
            'name': 'Lv15: Fetid Caves',
            'rec': 15,
            'enemies': [
                ('Vampire Lord', 55, 16),
                ('Abyssal Guardian', 60, 15),
                ('Adult Wyvern', 57, 16),
            ],
        },
        {
            'name': 'Lv15: Night Watch',
            'rec': 15,
            'enemies': [
                ('Vampire Lord', 56, 14),
                ('Adult Wyvern', 61, 14),
                ('Abyssal Guardian', 57, 15),
            ],
        },
        {
            'name': 'Lv15: Supply Run',
            'rec': 15,
            'enemies': [
                ('Vampire Lord', 61, 15),
                ('Adult Wyvern', 59, 15),
                ('Adult Wyvern', 55, 15),
                ('Lich Acolyte', 59, 15),
            ],
        },
        {
            'name': 'Lv15: Missing Scout',
            'rec': 15,
            'enemies': [
                ('Adult Wyvern', 58, 15),
                ('Adamantine Golem', 62, 16),
                ('Vampire Lord', 59, 16),
            ],
        },
        {
            'name': 'Lv15: Troubled Hamlet',
            'rec': 15,
            'enemies': [
                ('Adamantine Golem', 64, 16),
                ('Vampire Lord', 61, 16),
                ('Vampire Lord', 60, 14),
            ],
        },
        {
            'name': 'Lv15: Roadblock',
            'rec': 15,
            'enemies': [
                ('Adult Wyvern', 56, 15),
                ('Adult Wyvern', 55, 16),
                ('Adult Wyvern', 55, 15),
                ('Adamantine Golem', 59, 15),
            ],
        },
        {
            'name': 'Lv15: Old Ruins',
            'rec': 15,
            'enemies': [
                ('Abyssal Guardian', 58, 16),
                ('Lich Acolyte', 59, 16),
                ('Vampire Lord', 58, 15),
            ],
        },
        {
            'name': 'Lv15: Lost Caravan',
            'rec': 15,
            'enemies': [
                ('Abyssal Guardian', 60, 16),
                ('Vampire Lord', 58, 14),
                ('Lich Acolyte', 59, 16),
            ],
        },
    ],
    16: [
        {
            'name': 'Lv16: Pest Control',
            'rec': 16,
            'enemies': [
                ('Void Knight', 59, 16),
                ('Balor’s Hand', 58, 16),
                ('Ancient Treant', 61, 16),
                ('Arch Lich’s Warden', 64, 16),
            ],
        },
        {
            'name': 'Lv16: Skirmish on the Road',
            'rec': 16,
            'enemies': [
                ('Ancient Treant', 64, 17),
                ('Arch Lich’s Warden', 64, 15),
                ('Young Dragon', 64, 16),
            ],
        },
        {
            'name': 'Lv16: Shadows in the Alley',
            'rec': 16,
            'enemies': [
                ('Ancient Treant', 64, 15),
                ('Ancient Treant', 62, 17),
                ('Arch Lich’s Warden', 58, 15),
            ],
        },
        {
            'name': 'Lv16: Broken Shrine',
            'rec': 16,
            'enemies': [
                ('Balor’s Hand', 60, 15),
                ('Balor’s Hand', 64, 16),
                ('Arch Lich’s Warden', 59, 16),
                ('Young Dragon', 62, 16),
            ],
        },
        {
            'name': 'Lv16: Forest Alarm',
            'rec': 16,
            'enemies': [
                ('Ancient Treant', 59, 16),
                ('Balor’s Hand', 63, 16),
                ('Young Dragon', 63, 16),
            ],
        },
        {
            'name': 'Lv16: Howls at Dusk',
            'rec': 16,
            'enemies': [
                ('Young Dragon', 64, 16),
                ('Void Knight', 63, 16),
                ('Void Knight', 61, 16),
            ],
        },
        {
            'name': 'Lv16: Bandit Toll',
            'rec': 16,
            'enemies': [
                ('Arch Lich’s Warden', 60, 16),
                ('Ancient Treant', 59, 16),
                ('Ancient Treant', 62, 15),
                ('Balor’s Hand', 58, 17),
            ],
        },
        {
            'name': 'Lv16: Fetid Caves',
            'rec': 16,
            'enemies': [
                ('Arch Lich’s Warden', 60, 17),
                ('Ancient Treant', 60, 17),
                ('Balor’s Hand', 64, 15),
            ],
        },
        {
            'name': 'Lv16: Night Watch',
            'rec': 16,
            'enemies': [
                ('Balor’s Hand', 58, 16),
                ('Young Dragon', 63, 15),
                ('Young Dragon', 62, 15),
            ],
        },
        {
            'name': 'Lv16: Supply Run',
            'rec': 16,
            'enemies': [
                ('Young Dragon', 61, 17),
                ('Young Dragon', 65, 16),
                ('Ancient Treant', 64, 16),
                ('Arch Lich’s Warden', 62, 15),
            ],
        },
        {
            'name': 'Lv16: Missing Scout',
            'rec': 16,
            'enemies': [
                ('Arch Lich’s Warden', 58, 16),
                ('Balor’s Hand', 59, 16),
                ('Arch Lich’s Warden', 61, 15),
            ],
        },
        {
            'name': 'Lv16: Troubled Hamlet',
            'rec': 16,
            'enemies': [
                ('Ancient Treant', 59, 16),
                ('Void Knight', 59, 15),
                ('Young Dragon', 62, 15),
            ],
        },
        {
            'name': 'Lv16: Roadblock',
            'rec': 16,
            'enemies': [
                ('Arch Lich’s Warden', 64, 17),
                ('Arch Lich’s Warden', 64, 17),
                ('Young Dragon', 66, 16),
                ('Young Dragon', 65, 17),
            ],
        },
        {
            'name': 'Lv16: Old Ruins',
            'rec': 16,
            'enemies': [
                ('Void Knight', 63, 17),
                ('Ancient Treant', 64, 17),
                ('Young Dragon', 63, 15),
            ],
        },
        {
            'name': 'Lv16: Lost Caravan',
            'rec': 16,
            'enemies': [
                ('Void Knight', 64, 16),
                ('Ancient Treant', 59, 15),
                ('Balor’s Hand', 63, 17),
            ],
        },
    ],
    17: [
        {
            'name': 'Lv17: Pest Control',
            'rec': 17,
            'enemies': [
                ('Pit Fiend', 61, 18),
                ('Adult Dragon', 65, 17),
                ('Adult Dragon', 69, 16),
                ('Avatar of Storms', 64, 18),
            ],
        },
        {
            'name': 'Lv17: Skirmish on the Road',
            'rec': 17,
            'enemies': [
                ('Elder Sphinx', 63, 17),
                ('Elder Sphinx', 63, 17),
                ('Elder Sphinx', 61, 16),
            ],
        },
        {
            'name': 'Lv17: Shadows in the Alley',
            'rec': 17,
            'enemies': [
                ('Arch Lich', 66, 16),
                ('Arch Lich', 63, 16),
                ('Adult Dragon', 65, 16),
            ],
        },
        {
            'name': 'Lv17: Broken Shrine',
            'rec': 17,
            'enemies': [
                ('Elder Sphinx', 65, 16),
                ('Arch Lich', 63, 16),
                ('Elder Sphinx', 67, 16),
                ('Arch Lich', 65, 17),
            ],
        },
        {
            'name': 'Lv17: Forest Alarm',
            'rec': 17,
            'enemies': [
                ('Avatar of Storms', 61, 16),
                ('Avatar of Storms', 63, 17),
                ('Arch Lich', 65, 18),
            ],
        },
        {
            'name': 'Lv17: Howls at Dusk',
            'rec': 17,
            'enemies': [
                ('Arch Lich', 65, 17),
                ('Adult Dragon', 69, 18),
                ('Elder Sphinx', 64, 17),
            ],
        },
        {
            'name': 'Lv17: Bandit Toll',
            'rec': 17,
            'enemies': [
                ('Arch Lich', 63, 17),
                ('Elder Sphinx', 62, 18),
                ('Elder Sphinx', 62, 17),
                ('Avatar of Storms', 62, 18),
            ],
        },
        {
            'name': 'Lv17: Fetid Caves',
            'rec': 17,
            'enemies': [
                ('Pit Fiend', 66, 17),
                ('Elder Sphinx', 67, 16),
                ('Arch Lich', 67, 16),
            ],
        },
        {
            'name': 'Lv17: Night Watch',
            'rec': 17,
            'enemies': [
                ('Arch Lich', 66, 17),
                ('Elder Sphinx', 64, 16),
                ('Adult Dragon', 68, 18),
            ],
        },
        {
            'name': 'Lv17: Supply Run',
            'rec': 17,
            'enemies': [
                ('Adult Dragon', 65, 18),
                ('Adult Dragon', 70, 18),
                ('Avatar of Storms', 62, 17),
                ('Arch Lich', 65, 17),
            ],
        },
        {
            'name': 'Lv17: Missing Scout',
            'rec': 17,
            'enemies': [
                ('Arch Lich', 66, 16),
                ('Arch Lich', 61, 17),
                ('Avatar of Storms', 66, 16),
            ],
        },
        {
            'name': 'Lv17: Troubled Hamlet',
            'rec': 17,
            'enemies': [
                ('Avatar of Storms', 62, 17),
                ('Pit Fiend', 64, 16),
                ('Adult Dragon', 70, 17),
            ],
        },
        {
            'name': 'Lv17: Roadblock',
            'rec': 17,
            'enemies': [
                ('Avatar of Storms', 66, 17),
                ('Adult Dragon', 65, 16),
                ('Arch Lich', 61, 17),
                ('Elder Sphinx', 61, 17),
            ],
        },
        {
            'name': 'Lv17: Old Ruins',
            'rec': 17,
            'enemies': [
                ('Arch Lich', 64, 17),
                ('Avatar of Storms', 61, 17),
                ('Adult Dragon', 65, 16),
            ],
        },
        {
            'name': 'Lv17: Lost Caravan',
            'rec': 17,
            'enemies': [
                ('Adult Dragon', 66, 17),
                ('Arch Lich', 65, 17),
                ('Pit Fiend', 62, 16),
            ],
        },
    ],
    18: [
        {
            'name': 'Lv18: Pest Control',
            'rec': 18,
            'enemies': [
                ('Demon Prince’s Herald', 66, 18),
                ('Demon Prince’s Herald', 65, 19),
                ('Primordial Titan', 66, 17),
                ('Elder Dragon', 72, 18),
            ],
        },
        {
            'name': 'Lv18: Skirmish on the Road',
            'rec': 18,
            'enemies': [
                ('Leviathan', 67, 17),
                ('Leviathan', 69, 17),
                ('Primordial Titan', 70, 18),
            ],
        },
        {
            'name': 'Lv18: Shadows in the Alley',
            'rec': 18,
            'enemies': [
                ('Leviathan', 66, 18),
                ('Time Wyrm', 68, 17),
                ('Time Wyrm', 68, 17),
            ],
        },
        {
            'name': 'Lv18: Broken Shrine',
            'rec': 18,
            'enemies': [
                ('Demon Prince’s Herald', 65, 17),
                ('Time Wyrm', 65, 18),
                ('Leviathan', 68, 18),
                ('Elder Dragon', 68, 18),
            ],
        },
        {
            'name': 'Lv18: Forest Alarm',
            'rec': 18,
            'enemies': [
                ('Demon Prince’s Herald', 70, 18),
                ('Leviathan', 68, 17),
                ('Time Wyrm', 66, 19),
            ],
        },
        {
            'name': 'Lv18: Howls at Dusk',
            'rec': 18,
            'enemies': [
                ('Demon Prince’s Herald', 67, 17),
                ('Time Wyrm', 69, 17),
                ('Elder Dragon', 67, 17),
            ],
        },
        {
            'name': 'Lv18: Bandit Toll',
            'rec': 18,
            'enemies': [
                ('Elder Dragon', 68, 19),
                ('Demon Prince’s Herald', 68, 19),
                ('Primordial Titan', 68, 18),
                ('Demon Prince’s Herald', 69, 18),
            ],
        },
        {
            'name': 'Lv18: Fetid Caves',
            'rec': 18,
            'enemies': [
                ('Primordial Titan', 64, 19),
                ('Elder Dragon', 70, 18),
                ('Time Wyrm', 65, 17),
            ],
        },
        {
            'name': 'Lv18: Night Watch',
            'rec': 18,
            'enemies': [
                ('Leviathan', 67, 17),
                ('Time Wyrm', 67, 17),
                ('Time Wyrm', 67, 17),
            ],
        },
        {
            'name': 'Lv18: Supply Run',
            'rec': 18,
            'enemies': [
                ('Primordial Titan', 64, 17),
                ('Time Wyrm', 69, 18),
                ('Elder Dragon', 68, 18),
                ('Primordial Titan', 70, 19),
            ],
        },
        {
            'name': 'Lv18: Missing Scout',
            'rec': 18,
            'enemies': [
                ('Leviathan', 69, 18),
                ('Time Wyrm', 64, 19),
                ('Demon Prince’s Herald', 70, 18),
            ],
        },
        {
            'name': 'Lv18: Troubled Hamlet',
            'rec': 18,
            'enemies': [
                ('Elder Dragon', 69, 18),
                ('Primordial Titan', 70, 18),
                ('Elder Dragon', 73, 18),
            ],
        },
        {
            'name': 'Lv18: Roadblock',
            'rec': 18,
            'enemies': [
                ('Demon Prince’s Herald', 66, 18),
                ('Time Wyrm', 68, 18),
                ('Time Wyrm', 66, 18),
                ('Elder Dragon', 68, 19),
            ],
        },
        {
            'name': 'Lv18: Old Ruins',
            'rec': 18,
            'enemies': [
                ('Primordial Titan', 65, 18),
                ('Leviathan', 68, 17),
                ('Elder Dragon', 72, 18),
            ],
        },
        {
            'name': 'Lv18: Lost Caravan',
            'rec': 18,
            'enemies': [
                ('Leviathan', 64, 17),
                ('Time Wyrm', 67, 17),
                ('Leviathan', 68, 18),
            ],
        },
    ],
    19: [
        {
            'name': 'Lv19: Pest Control',
            'rec': 19,
            'enemies': [
                ('Solar Fallen', 68, 19),
                ('High Lich', 69, 19),
                ('Ancient Dragon', 73, 19),
                ('High Lich', 67, 20),
            ],
        },
        {
            'name': 'Lv19: Skirmish on the Road',
            'rec': 19,
            'enemies': [
                ('Solar Fallen', 69, 19),
                ('High Lich', 72, 18),
                ('Elder Beholder', 72, 18),
            ],
        },
        {
            'name': 'Lv19: Shadows in the Alley',
            'rec': 19,
            'enemies': [
                ('Void Behemoth', 69, 18),
                ('Solar Fallen', 73, 19),
                ('Void Behemoth', 72, 20),
            ],
        },
        {
            'name': 'Lv19: Broken Shrine',
            'rec': 19,
            'enemies': [
                ('High Lich', 69, 19),
                ('Solar Fallen', 69, 19),
                ('Void Behemoth', 73, 19),
                ('Solar Fallen', 70, 19),
            ],
        },
        {
            'name': 'Lv19: Forest Alarm',
            'rec': 19,
            'enemies': [
                ('Void Behemoth', 68, 18),
                ('Elder Beholder', 69, 20),
                ('Ancient Dragon', 74, 20),
            ],
        },
        {
            'name': 'Lv19: Howls at Dusk',
            'rec': 19,
            'enemies': [
                ('Ancient Dragon', 76, 19),
                ('Ancient Dragon', 73, 19),
                ('Ancient Dragon', 73, 19),
            ],
        },
        {
            'name': 'Lv19: Bandit Toll',
            'rec': 19,
            'enemies': [
                ('Ancient Dragon', 73, 19),
                ('Ancient Dragon', 74, 19),
                ('Elder Beholder', 69, 18),
                ('Solar Fallen', 69, 20),
            ],
        },
        {
            'name': 'Lv19: Fetid Caves',
            'rec': 19,
            'enemies': [
                ('Solar Fallen', 68, 19),
                ('Ancient Dragon', 73, 20),
                ('Ancient Dragon', 75, 19),
            ],
        },
        {
            'name': 'Lv19: Night Watch',
            'rec': 19,
            'enemies': [
                ('Solar Fallen', 72, 20),
                ('Ancient Dragon', 76, 19),
                ('Void Behemoth', 72, 19),
            ],
        },
        {
            'name': 'Lv19: Supply Run',
            'rec': 19,
            'enemies': [
                ('Void Behemoth', 73, 20),
                ('Solar Fallen', 67, 18),
                ('Void Behemoth', 73, 19),
                ('Ancient Dragon', 74, 18),
            ],
        },
        {
            'name': 'Lv19: Missing Scout',
            'rec': 19,
            'enemies': [
                ('Solar Fallen', 68, 19),
                ('High Lich', 73, 20),
                ('Solar Fallen', 69, 20),
            ],
        },
        {
            'name': 'Lv19: Troubled Hamlet',
            'rec': 19,
            'enemies': [
                ('Ancient Dragon', 72, 19),
                ('Void Behemoth', 67, 19),
                ('Solar Fallen', 70, 19),
            ],
        },
        {
            'name': 'Lv19: Roadblock',
            'rec': 19,
            'enemies': [
                ('High Lich', 68, 19),
                ('Ancient Dragon', 76, 19),
                ('Void Behemoth', 69, 18),
                ('Void Behemoth', 68, 20),
            ],
        },
        {
            'name': 'Lv19: Old Ruins',
            'rec': 19,
            'enemies': [
                ('Ancient Dragon', 73, 19),
                ('Solar Fallen', 68, 20),
                ('Solar Fallen', 72, 20),
            ],
        },
        {
            'name': 'Lv19: Lost Caravan',
            'rec': 19,
            'enemies': [
                ('Elder Beholder', 73, 18),
                ('Ancient Dragon', 76, 19),
                ('Elder Beholder', 72, 19),
            ],
        },
    ],
    20: [
        {
            'name': 'Lv20: Pest Control',
            'rec': 20,
            'enemies': [
                ('Eternal Phoenix', 71, 19),
                ('Demon Lord', 73, 20),
                ('Lich King', 71, 20),
                ('Demon Lord', 70, 20),
            ],
        },
        {
            'name': 'Lv20: Skirmish on the Road',
            'rec': 20,
            'enemies': [
                ('Demon Lord', 76, 19),
                ('World-Ender Dragon', 76, 21),
                ('Eternal Phoenix', 70, 20),
            ],
        },
        {
            'name': 'Lv20: Shadows in the Alley',
            'rec': 20,
            'enemies': [
                ('Eternal Phoenix', 75, 20),
                ('Demon Lord', 75, 19),
                ('Lich King', 74, 21),
            ],
        },
        {
            'name': 'Lv20: Broken Shrine',
            'rec': 20,
            'enemies': [
                ('Eternal Phoenix', 70, 21),
                ('Lich King', 72, 20),
                ('Titan of Ruin', 70, 20),
                ('Lich King', 74, 21),
            ],
        },
        {
            'name': 'Lv20: Forest Alarm',
            'rec': 20,
            'enemies': [
                ('Demon Lord', 75, 20),
                ('Demon Lord', 71, 19),
                ('Eternal Phoenix', 74, 20),
            ],
        },
        {
            'name': 'Lv20: Howls at Dusk',
            'rec': 20,
            'enemies': [
                ('World-Ender Dragon', 74, 20),
                ('Demon Lord', 70, 20),
                ('Titan of Ruin', 73, 20),
            ],
        },
        {
            'name': 'Lv20: Bandit Toll',
            'rec': 20,
            'enemies': [
                ('Demon Lord', 72, 20),
                ('Lich King', 71, 21),
                ('Eternal Phoenix', 75, 21),
                ('Lich King', 73, 21),
            ],
        },
        {
            'name': 'Lv20: Fetid Caves',
            'rec': 20,
            'enemies': [
                ('World-Ender Dragon', 75, 19),
                ('World-Ender Dragon', 73, 21),
                ('World-Ender Dragon', 78, 20),
            ],
        },
        {
            'name': 'Lv20: Night Watch',
            'rec': 20,
            'enemies': [
                ('Eternal Phoenix', 72, 20),
                ('Demon Lord', 73, 19),
                ('Lich King', 72, 19),
            ],
        },
        {
            'name': 'Lv20: Supply Run',
            'rec': 20,
            'enemies': [
                ('Titan of Ruin', 72, 21),
                ('Eternal Phoenix', 72, 19),
                ('Titan of Ruin', 70, 21),
                ('Lich King', 73, 21),
            ],
        },
        {
            'name': 'Lv20: Missing Scout',
            'rec': 20,
            'enemies': [
                ('Demon Lord', 74, 20),
                ('Demon Lord', 74, 19),
                ('Titan of Ruin', 72, 21),
            ],
        },
        {
            'name': 'Lv20: Troubled Hamlet',
            'rec': 20,
            'enemies': [
                ('Titan of Ruin', 72, 20),
                ('World-Ender Dragon', 73, 20),
                ('Lich King', 70, 20),
            ],
        },
        {
            'name': 'Lv20: Roadblock',
            'rec': 20,
            'enemies': [
                ('Eternal Phoenix', 71, 20),
                ('World-Ender Dragon', 74, 20),
                ('World-Ender Dragon', 78, 21),
                ('Eternal Phoenix', 72, 21),
            ],
        },
        {
            'name': 'Lv20: Old Ruins',
            'rec': 20,
            'enemies': [
                ('Lich King', 72, 20),
                ('Demon Lord', 74, 21),
                ('Eternal Phoenix', 72, 21),
            ],
        },
        {
            'name': 'Lv20: Lost Caravan',
            'rec': 20,
            'enemies': [
                ('Demon Lord', 72, 21),
                ('Titan of Ruin', 74, 19),
                ('Demon Lord', 75, 20),
            ],
        },
    ],
}

def calculate_enemy_range(party_size: int, quest_level: int) -> tuple:
    """Calculate enemy count range based on party size and quest level.
    
    Base ranges by level:
    - Levels 1-10: 1-3 enemies
    - Levels 11-19: 2-4 enemies  
    - Level 20: 4-5 enemies
    
    Scaling: +1 to both min and max for each additional party member beyond 1
    """
    # Base ranges by level
    if quest_level <= 10:
        base_min, base_max = 1, 3
    elif quest_level <= 19:
        base_min, base_max = 2, 4
    else:  # Level 20
        base_min, base_max = 4, 5
    
    # Scale by party size (add party_size - 1 to both min and max)
    scaling = party_size - 1
    final_min = base_min + scaling
    final_max = base_max + scaling
    
    return final_min, final_max

def generate_quests(gs: GameState):
    # Generate three quests: one at player level, one at +1, one at +2
    import random
    max_lvl = max((p.level for p in gs.players), default=1)
    party_size = len(gs.players)
    
    def pick_for(t):
        tt = clamp(t, 1, 20)
        pool = QUEST_POOLS.get(tt, [])
        if not pool:
            return {'name': f'Lv{tt}: Random Task', 'rec': tt, 'enemies': []}
        
        # Pick a base quest and modify enemy counts based on party size
        base_quest = random.choice(pool).copy()
        
        # Calculate enemy count range for this level and party size
        min_enemies, max_enemies = calculate_enemy_range(party_size, tt)
        target_enemy_count = random.randint(min_enemies, max_enemies)
        
        # Scale the enemy list to match target count
        original_enemies = base_quest['enemies'][:]
        new_enemies = []
        
        # If we need more enemies than in the original quest, duplicate some
        current_count = sum(count for _, _, count in original_enemies)
        if target_enemy_count > current_count:
            # Add more enemies by duplicating existing ones
            while sum(count for _, _, count in new_enemies) < target_enemy_count:
                for enemy_name, enemy_hp, _ in original_enemies:
                    if sum(count for _, _, count in new_enemies) < target_enemy_count:
                        new_enemies.append((enemy_name, enemy_hp, 1))
        else:
            # Use original enemies but adjust counts if needed
            remaining = target_enemy_count
            for enemy_name, enemy_hp, count in original_enemies:
                if remaining > 0:
                    actual_count = min(count, remaining)
                    new_enemies.append((enemy_name, enemy_hp, actual_count))
                    remaining -= actual_count
        
        base_quest['enemies'] = new_enemies
        return base_quest

    qs = []
    qs.append(pick_for(max_lvl))
    qs.append(pick_for(max_lvl+1))
    qs.append(pick_for(max_lvl+2))
    gs.daily_quests = qs

def get_appropriate_materials_for_rarity(target_rarity: str) -> dict:
    """Get materials appropriate for crafting items of a specific rarity."""
    rarity_tiers = ["Common", "Uncommon", "Rare", "Epic", "Legendary"]
    target_index = rarity_tiers.index(target_rarity)
    
    # Define which material rarities can be used for each target rarity
    allowed_material_rarities = {
        "Common": ["Common"],  # Only common materials
        "Uncommon": ["Common", "Uncommon"],  # Common + Uncommon materials
        "Rare": ["Common", "Uncommon", "Rare"],  # Up to Rare materials
        "Epic": ["Uncommon", "Rare", "Epic"],  # Mid to high-tier materials
        "Legendary": ["Rare", "Epic", "Legendary"]  # Only high-tier materials
    }
    
    usable_rarities = allowed_material_rarities[target_rarity]
    
    # Collect all materials from allowed rarities
    all_materials = []
    for rarity in usable_rarities:
        if rarity in UPGRADE_MATERIAL_POOLS:
            for source_type in UPGRADE_MATERIAL_POOLS[rarity]:
                all_materials.extend(UPGRADE_MATERIAL_POOLS[rarity][source_type])
    
    return all_materials, usable_rarities

def generate_blacksmith_recipes(gs: GameState):
    """Generate logical blacksmith recipes using appropriate materials for each rarity."""
    # Initialize empty recipe structure
    gs.daily_recipes = {
        "Common": {},
        "Uncommon": {},
        "Rare": {},
        "Epic": {},
        "Legendary": {}
    }
    
    rarities = ["Common", "Uncommon", "Rare", "Epic", "Legendary"]
    
    # Generate weapon recipes with appropriate materials
    weapon_recipe_count = random.randint(3, 6)
    all_weapon_types = MELEE_WEAPONS + RANGED_WEAPONS
    for _ in range(weapon_recipe_count):
        rarity = random.choices(rarities, weights=[35, 25, 20, 15, 5])[0]
        weapon_type = random.choice(all_weapon_types)
        
        weapon_prefixes = {
            "Common": ["Forged", "Crafted", "Apprentice", "Simple"],
            "Uncommon": ["Tempered", "Balanced", "Skilled", "Enhanced"],
            "Rare": ["Masterwork", "Enchanted", "Superior", "Refined"],
            "Epic": ["Legendary", "Astral", "Voidforged", "Ancient"],
            "Legendary": ["Divine", "Celestial", "Dragonforged", "Ultimate"]
        }
        prefix = random.choice(weapon_prefixes[rarity])
        weapon_name = f"{prefix} {weapon_type}"
        
        # Use appropriate materials for this rarity
        available_materials, material_rarities = get_appropriate_materials_for_rarity(rarity)
        
        materials_needed = {}
        material_count = random.randint(3, 5)  # Ensure at least 3 materials
        
        # Higher rarity items require fewer but rarer materials
        quantity_ranges = {
            "Common": (3, 8),
            "Uncommon": (2, 6), 
            "Rare": (2, 5),
            "Epic": (1, 4),
            "Legendary": (1, 3)
        }
        
        min_qty, max_qty = quantity_ranges[rarity]
        
        # Ensure at least 2 materials are the same rarity as the item
        same_rarity_materials = []
        if rarity in UPGRADE_MATERIAL_POOLS:
            for source_type in UPGRADE_MATERIAL_POOLS[rarity]:
                same_rarity_materials.extend(UPGRADE_MATERIAL_POOLS[rarity][source_type])
        
        # Add at least 2 materials of the same rarity
        materials_added = 0
        if same_rarity_materials:
            for _ in range(min(2, len(same_rarity_materials), material_count)):
                material = random.choice(same_rarity_materials)
                if material not in materials_needed:  # Avoid duplicates
                    quantity = random.randint(min_qty, max_qty)
                    materials_needed[material] = quantity
                    materials_added += 1
        
        # Fill remaining slots with any appropriate materials
        while materials_added < material_count and len(materials_needed) < material_count:
            material = random.choice(available_materials)
            if material not in materials_needed:  # Avoid duplicates
                quantity = random.randint(min_qty, max_qty)
                materials_needed[material] = quantity
                materials_added += 1
        
        gs.daily_recipes[rarity][weapon_name] = materials_needed
    
    # Generate armor recipes with appropriate materials
    armor_recipe_count = random.randint(3, 6)
    for _ in range(armor_recipe_count):
        rarity = random.choices(rarities, weights=[35, 25, 20, 15, 5])[0]
        armor_item = random.choice(ARMOR_ITEMS[rarity])
        
        # Use appropriate materials for this rarity
        available_materials, material_rarities = get_appropriate_materials_for_rarity(rarity)
        
        materials_needed = {}
        material_count = random.randint(3, 5)  # Ensure at least 3 materials
        
        quantity_ranges = {
            "Common": (3, 10),
            "Uncommon": (2, 7),
            "Rare": (2, 6),
            "Epic": (1, 4),
            "Legendary": (1, 3)
        }
        
        min_qty, max_qty = quantity_ranges[rarity]
        
        # Ensure at least 2 materials are the same rarity as the item
        same_rarity_materials = []
        if rarity in UPGRADE_MATERIAL_POOLS:
            for source_type in UPGRADE_MATERIAL_POOLS[rarity]:
                same_rarity_materials.extend(UPGRADE_MATERIAL_POOLS[rarity][source_type])
        
        # Add at least 2 materials of the same rarity
        materials_added = 0
        if same_rarity_materials:
            for _ in range(min(2, len(same_rarity_materials), material_count)):
                material = random.choice(same_rarity_materials)
                if material not in materials_needed:  # Avoid duplicates
                    quantity = random.randint(min_qty, max_qty)
                    materials_needed[material] = quantity
                    materials_added += 1
        
        # Fill remaining slots with any appropriate materials
        while materials_added < material_count and len(materials_needed) < material_count:
            material = random.choice(available_materials)
            if material not in materials_needed:  # Avoid duplicates
                quantity = random.randint(min_qty, max_qty)
                materials_needed[material] = quantity
                materials_added += 1
        
        gs.daily_recipes[rarity][armor_item["name"]] = materials_needed
    
    # Generate jewelry recipes with appropriate materials
    jewelry_recipe_count = random.randint(2, 4)
    for _ in range(jewelry_recipe_count):
        rarity = random.choices(rarities, weights=[35, 25, 20, 15, 5])[0]
        jewelry_type = random.choice(["necklaces", "rings"])
        jewelry_item = random.choice(JEWELRY_ITEMS[rarity][jewelry_type])
        
        # Use appropriate materials for this rarity
        available_materials, material_rarities = get_appropriate_materials_for_rarity(rarity)
        
        materials_needed = {}
        material_count = random.randint(3, 4)  # Ensure at least 3 materials
        
        quantity_ranges = {
            "Common": (2, 5),
            "Uncommon": (1, 4),
            "Rare": (1, 3),
            "Epic": (1, 2),
            "Legendary": (1, 2)
        }
        
        min_qty, max_qty = quantity_ranges[rarity]
        
        # Ensure at least 2 materials are the same rarity as the item
        same_rarity_materials = []
        if rarity in UPGRADE_MATERIAL_POOLS:
            for source_type in UPGRADE_MATERIAL_POOLS[rarity]:
                same_rarity_materials.extend(UPGRADE_MATERIAL_POOLS[rarity][source_type])
        
        # Add at least 2 materials of the same rarity
        materials_added = 0
        if same_rarity_materials:
            for _ in range(min(2, len(same_rarity_materials), material_count)):
                material = random.choice(same_rarity_materials)
                if material not in materials_needed:  # Avoid duplicates
                    quantity = random.randint(min_qty, max_qty)
                    materials_needed[material] = quantity
                    materials_added += 1
        
        # Fill remaining slots with any appropriate materials
        while materials_added < material_count and len(materials_needed) < material_count:
            material = random.choice(available_materials)
            if material not in materials_needed:  # Avoid duplicates
                quantity = random.randint(min_qty, max_qty)
                materials_needed[material] = quantity
                materials_added += 1
        
        gs.daily_recipes[rarity][jewelry_item["name"]] = materials_needed
    
    # Generate miscellaneous item recipes with appropriate materials
    misc_recipe_count = random.randint(1, 3)
    misc_items = ["Tool Kit", "Repair Kit", "Utility Belt", "Camping Gear", "Adventurer's Pack",
                  "Lockpick Set", "Survival Kit", "First Aid Kit", "Explorer's Compass", "Magic Focus"]
    for _ in range(misc_recipe_count):
        rarity = random.choices(rarities, weights=[40, 30, 20, 8, 2])[0]
        
        misc_prefixes = {
            "Common": ["Basic", "Simple", "Crude", "Standard"],
            "Uncommon": ["Quality", "Fine", "Improved", "Enhanced"],
            "Rare": ["Superior", "Masterwork", "Enchanted", "Professional"],
            "Epic": ["Expert", "Master", "Legendary", "Arcane"],
            "Legendary": ["Divine", "Ultimate", "Perfect", "Transcendent"]
        }
        prefix = random.choice(misc_prefixes[rarity])
        base_name = random.choice(misc_items)
        item_name = f"{prefix} {base_name}"
        
        # Use appropriate materials for this rarity
        available_materials, material_rarities = get_appropriate_materials_for_rarity(rarity)
        materials_needed = {}
        material_count = random.randint(3, 5)  # Ensure at least 3 materials
        
        quantity_ranges = {
            "Common": (2, 6),
            "Uncommon": (2, 5),
            "Rare": (1, 4),
            "Epic": (1, 3),
            "Legendary": (1, 2)
        }
        
        min_qty, max_qty = quantity_ranges[rarity]
        
        # Ensure at least 2 materials are the same rarity as the item
        same_rarity_materials = []
        if rarity in UPGRADE_MATERIAL_POOLS:
            for source_type in UPGRADE_MATERIAL_POOLS[rarity]:
                same_rarity_materials.extend(UPGRADE_MATERIAL_POOLS[rarity][source_type])
        
        # Add at least 2 materials of the same rarity
        materials_added = 0
        if same_rarity_materials:
            for _ in range(min(2, len(same_rarity_materials), material_count)):
                material = random.choice(same_rarity_materials)
                if material not in materials_needed:  # Avoid duplicates
                    quantity = random.randint(min_qty, max_qty)
                    materials_needed[material] = quantity
                    materials_added += 1
        
        # Fill remaining slots with any appropriate materials
        while materials_added < material_count and len(materials_needed) < material_count:
            material = random.choice(available_materials)
            if material not in materials_needed:  # Avoid duplicates
                quantity = random.randint(min_qty, max_qty)
                materials_needed[material] = quantity
                materials_added += 1
        
        gs.daily_recipes[rarity][item_name] = materials_needed

def generate_blacksmith_shop(gs: GameState):
    """Generate blacksmith shop inventory with weapons, armor, rings, and necklaces."""
    gs.blacksmith_shop = {}
    
    # Helper function to add items to shop
    def add_shop_item(name: str, rarity: str, item_type: str, price: int, qty: int = 1, **kwargs):
        gs.blacksmith_shop[name] = {
            "rarity": rarity,
            "type": item_type,
            "price": price,
            "qty": qty,
            **kwargs
        }
    
    # Generate weapons (3-5 items)
    weapon_count = random.randint(3, 5)
    for _ in range(weapon_count):
        rarity = random.choices(["Common", "Uncommon", "Rare", "Epic"], weights=[40, 35, 20, 5])[0]
        weapon_type = random.choice(MELEE_WEAPONS + RANGED_WEAPONS)
        level = 1  # All blacksmith items start at level 1
        
        # Generate weapon name
        weapon_prefixes = {
            "Common": ["Forged", "Crafted", "Simple", "Basic"],
            "Uncommon": ["Tempered", "Enhanced", "Quality", "Fine"],
            "Rare": ["Masterwork", "Superior", "Enchanted", "Refined"],
            "Epic": ["Legendary", "Ancient", "Voidforged", "Astral"]
        }
        prefix = random.choice(weapon_prefixes[rarity])
        weapon_name = f"{prefix} {weapon_type}"
        
        # Calculate price (base price only since all are level 1)
        base_prices = {"Common": 50, "Uncommon": 150, "Rare": 400, "Epic": 1000}
        price = base_prices[rarity]
        
        add_shop_item(weapon_name, rarity, "Weapon", price, 1, 
                     base=weapon_type, level=level)
    
    # Generate armor (2-4 items)
    armor_count = random.randint(2, 4)
    for _ in range(armor_count):
        rarity = random.choices(["Common", "Uncommon", "Rare", "Epic"], weights=[40, 35, 20, 5])[0]
        armor_item = random.choice(ARMOR_ITEMS[rarity])
        level = 1  # All blacksmith items start at level 1
        
        # Calculate price (base price only since all are level 1)
        base_prices = {"Common": 75, "Uncommon": 225, "Rare": 600, "Epic": 1500}
        price = base_prices[rarity]
        
        add_shop_item(armor_item["name"], rarity, "Armor", price, 1, level=level)
    
    # Generate rings (2-3 items)
    ring_count = random.randint(2, 3)
    for _ in range(ring_count):
        rarity = random.choices(["Common", "Uncommon", "Rare"], weights=[50, 35, 15])[0]
        ring_item = random.choice(JEWELRY_ITEMS[rarity]["rings"])
        level = 1  # All blacksmith items start at level 1
        
        # Calculate price (base price only since all are level 1)
        base_prices = {"Common": 40, "Uncommon": 120, "Rare": 350}
        price = base_prices[rarity]
        
        add_shop_item(ring_item["name"], rarity, "Jewelry", price, 1, 
                     jewelry_type="Ring", level=level)
    
    # Generate necklaces (2-3 items)
    necklace_count = random.randint(2, 3)
    for _ in range(necklace_count):
        rarity = random.choices(["Common", "Uncommon", "Rare"], weights=[50, 35, 15])[0]
        necklace_item = random.choice(JEWELRY_ITEMS[rarity]["necklaces"])
        level = 1  # All blacksmith items start at level 1
        
        # Calculate price (base price only since all are level 1)
        base_prices = {"Common": 60, "Uncommon": 180, "Rare": 500}
        price = base_prices[rarity]
        
        add_shop_item(necklace_item["name"], rarity, "Jewelry", price, 1, 
                     jewelry_type="Necklace", level=level)

def refresh_daily(gs: GameState):
    generate_market_stock(gs)
    generate_quests(gs)
    generate_blacksmith_recipes(gs)
    generate_blacksmith_shop(gs)

def bounties(gs: GameState):
    """Daily bounties: one mini-boss hunt (once per day).
    Scales with player tier, runs a short combat, gives XP/gold/loot on victory.
    """
    if not gs.players:
        print("No players in game.")
        return
    # Use first player as primary for daily checks
    p = gs.players[0]
    if p.daily_done.get("Bounties"):
        print("You have already completed a bounty today.")
        return

    import random

    # Choose boss level to be within +/-1 of the highest player level
    max_player_level = max((pl.level for pl in gs.players), default=1)
    boss_level = random.randint(max(1, max_player_level - 1), max_player_level + 1)
    boss_level = clamp(boss_level, 1, 20)
    # Cosmetic id for flavour
    boss_id = random.randint(1, 100)
    boss_name = f"Town Bounty — Warden #{boss_id}"

    # Build a simple mini-boss scaled to boss_level
    boss_hp = 20 + boss_level * 10
    boss = {
        'name': boss_name,
        'hp': boss_hp,
        'max_hp': boss_hp,
        'level': boss_level,
        'dmg': enemy_damage_for(boss_name, boss_level),
    }

    print(f"\n=== Bounties — Lv{boss_level} Encounter ===")
    print(f"A wanted mini-boss appears: {boss_name} (Lv{boss_level}) — {boss_hp} HP")
    print("Prepare for combat!")

    # Run combat with full party
    result = start_combat(gs, gs.players, [boss])
    if result == 'victory':
        # Reward: XP and gold scaled by the chosen boss level (buffed)
        xp_gain = 75 * boss_level
        gold_gain = 40 * boss_level
        
        # All surviving players get XP
        for pl in gs.players:
            if pl.hp > 0:
                award_xp(pl, gs, xp_gain)
        
        # Gold distribution based on inventory system
        surviving_players = [pl for pl in gs.players if pl.hp > 0]
        if gs.shared_inventory:
            # Shared inventory: give full gold to first surviving player
            if surviving_players:
                ensure_item(surviving_players[0].inventory, 'Gold', 'Common', gold_gain)
        else:
            # Separate inventories: split gold equally among surviving players
            if surviving_players:
                gold_per_player = gold_gain // len(surviving_players)
                for pl in surviving_players:
                    ensure_item(pl.inventory, 'Gold', 'Common', gold_per_player)
        # Mini-boss defeated: spawn a treasure chest with guaranteed gear
        print("🎉 Mini-boss defeated! A treasure chest appears!")
        print("You must roll a d20 and beat 10 to pick the lock.")
        roll = player_or_gm_roll(gs, 20, label='lockpick')
        print(f"Lockpick roll: {roll}")
        if roll > 10:
            # Success - give single gear item using chest_gear_drop
            max_wisdom = max(pl.wisdom for pl in gs.players if pl.hp > 0) if surviving_players else 10
            drop = chest_gear_drop(gs, boss_level, max_wisdom)
            if drop:
                # Chest gives only 1 gear item (not 1-3 like dungeon chests)
                if gs.shared_inventory:
                    # Shared inventory: give to first surviving player
                    add_equipment_drop(surviving_players[0], drop['name'], drop['rarity'], 1, level=1)
                else:
                    # Separate inventories: give to first surviving player (chest opener)
                    add_equipment_drop(surviving_players[0], drop['name'], drop['rarity'], 1, level=1)
                print(f"Chest opened! You found: {format_item(drop['name'], drop['rarity'])}")
            else:
                print("The chest was empty... how strange.")
        else:
            print("Lockpick failed. The chest remains sealed.")
        if gs.shared_inventory:
            print(f"Victory! Each surviving player gains {xp_gain} XP. Party gained {gold_gain}g.")
        else:
            surviving_count = len([pl for pl in gs.players if pl.hp > 0])
            if surviving_count > 0:
                gold_per_player = gold_gain // surviving_count
                print(f"Victory! Each surviving player gains {xp_gain} XP and {gold_per_player}g.")
            else:
                print(f"Victory! Each player gains {xp_gain} XP and {gold_gain}g.")
        p.daily_done['Bounties'] = True
        gs.completed_quest_today = True
        save_game(gs)
    elif result == 'retreat':
        print("You fled from the bounty. No reward given.")
    else:
        handle_party_defeat(gs)

# ------------- Town Loop -------------

def town_menu(gs: GameState):
    # Update GUI stats display when entering town
    global gui_instance
    if gui_instance:
        gui_instance.update_stats_display(gs)
    
    while True:
        print(f"\n=== Day {gs.day} — Town of Brightfall ===")
        print("You stand in the bustling square. Options:")
        print("1) Market — Buy/sell items and gear (anytime)")
        print("2) Blacksmith — Craft/upgrade gear (anytime)")
        print("3) Tavern — Drinks, Games & More (anytime)")
        print("4) Questboard — Pick a quest (anytime)")
        # Fixed slots for Bounties and Dungeons directly under Questboard
        if any(pl.level >= 3 for pl in gs.players):
            print("5) Bounties — Daily mini-boss hunts")
        else:
            print("5) Bounties — Locked (requires Lv3)")
        if any(pl.level >= 5 for pl in gs.players):
            print("6) Dungeons — 5/10/15 floors")
        else:
            print("6) Dungeons — Locked (requires Lv5)")
        
        # Check if daily activities are completed for all human players
        human_players = [p for p in gs.players if not p.is_npc]
        
        # Check if all human players have completed each activity
        all_fishing_done = all(p.daily_done.get("Fishing", False) for p in human_players) if human_players else False
        all_gathering_done = all(p.daily_done.get("Gathering", False) for p in human_players) if human_players else False
        all_hunting_done = all(p.daily_done.get("Hunting", False) for p in human_players) if human_players else False
        
        fishing_status = "Completed" if all_fishing_done else "once per day (10 XP)"
        gathering_status = "Completed" if all_gathering_done else "once per day (10 XP)"
        hunting_status = "Completed" if all_hunting_done else "once per day (10 XP)"
        
        print(f"7) Fishing — {fishing_status}")
        print(f"8) Gathering — {gathering_status}")
        print(f"9) Hunting — {hunting_status}")
        print("10) Equipment — Manage party gear (anytime)")
        print("11) Rest in inn — Go to next day (requires quest completion)")
        print("12) {Stats} — See stats")

        s = ask("Choose an option (or {Stats}, !background): ").strip()
        if s in {"{Stats}", "!background"} or (s.startswith("[") and s.endswith("]")):
            handle_admin_command(gs, s)
            continue

        try:
            sel = int(s)
        except:
            print("Invalid selection.")
            continue

        # Mapping with fixed positions:
        mapping = {
            1: market,
            2: blacksmith,
            3: tavern,
            4: questboard,
            7: fishing,
            8: gathering,
            9: hunting,
            10: party_equipment_management,
            11: rest_in_inn,
            12: lambda g: handle_admin_command(g, "{Stats}"),
        }

        # Bounties at 5 if unlocked
        if any(pl.level >= 3 for pl in gs.players):
            mapping[5] = bounties
        else:
            mapping[5] = None

        # Dungeons at 6 if unlocked
        if any(pl.level >= 5 for pl in gs.players):
            mapping[6] = dungeons
        else:
            mapping[6] = None

        func = mapping.get(sel)
        if func is None:
            print("That option is unavailable.")
            continue
        func(gs)

def market(gs: GameState):
    """Specialized market with different NPCs for each item type and mythic identification."""
    if not gs.players:
        print("No players in game.")
        return
    
    while True:
        print(f"\n=== Market District — Town of Brightfall ===")
        print("The market bustles with various merchants and specialists...")
        print()
        print("1) 🗡️  Gareth the Weaponsmith — Weapons & Combat Gear")
        print("2) 🛡️  Meredith the Armorer — Armor & Protection")  
        print("3) 💍  Jeweler Aldric — Rings & Necklaces")
        print("4) 🧪  Alchemist Vera — Potions & Materials")
        print("5) 🔮  Wizard Theron (Lv.20) — Mythic Identification")
        print("6) �  Sell Items")
        print("7) �🚪  Leave Market")
        
        choice = ask("Visit which merchant or service? ").strip()
        
        if choice == "1":
            visit_weapon_merchant(gs)
        elif choice == "2":
            visit_armor_merchant(gs)
        elif choice == "3":
            visit_jewelry_merchant(gs)
        elif choice == "4":
            visit_potion_merchant(gs)
        elif choice == "5":
            visit_mythic_identifier(gs)
        elif choice == "6":
            sell_items_menu(gs)
        elif choice == "7":
            return
        else:
            print("Invalid choice.")

def visit_weapon_merchant(gs: GameState):
    """Gareth the Weaponsmith - Specializes in weapons."""
    print(f"\n🗡️ === Gareth the Weaponsmith ===")
    print("\"Welcome, warrior! I've got the finest blades and bows in all the land!\"")
    
    # Filter weapons from market stock
    weapon_items = {name: data for name, data in gs.market_stock.items() 
                   if data.get("type") == "Weapon"}
    
    show_merchant_stock(gs, weapon_items, "Gareth has no weapons in stock right now.")

def visit_armor_merchant(gs: GameState):
    """Meredith the Armorer - Specializes in armor."""
    print(f"\n🛡️ === Meredith the Armorer ===")
    print("\"Good day! Need some proper protection? I craft the sturdiest armor around!\"")
    
    # Filter armor from market stock
    armor_items = {name: data for name, data in gs.market_stock.items() 
                  if data.get("type") == "Armor"}
    
    show_merchant_stock(gs, armor_items, "Meredith has no armor in stock right now.")

def visit_jewelry_merchant(gs: GameState):
    """Aldric the Jeweler - Specializes in jewelry."""
    print(f"\n💍 === Jeweler Aldric ===")
    print("\"Ah, a connoisseur of fine jewelry! These pieces will enhance your very essence!\"")
    
    # Filter jewelry from market stock
    jewelry_items = {name: data for name, data in gs.market_stock.items() 
                    if data.get("type") == "Jewelry"}
    
    show_merchant_stock(gs, jewelry_items, "Aldric has no jewelry in stock right now.")

def visit_potion_merchant(gs: GameState):
    """Vera the Alchemist - Specializes in consumables and materials."""
    print(f"\n🧪 === Alchemist Vera ===")
    print("\"Welcome to my laboratory! Potions, materials, and reagents for all your needs!\"")
    
    # Filter consumables and materials from market stock
    consumable_items = {name: data for name, data in gs.market_stock.items() 
                       if data.get("type") in ["Consumable", "Material"]}
    
    show_merchant_stock(gs, consumable_items, "Vera has no potions or materials in stock right now.")

def visit_mythic_identifier(gs: GameState):
    """Theron the Wizard - Level 20 mythic identifier and revival specialist."""
    print(f"\n🔮 === Wizard Theron the Mystic (Level 20) ===")
    print("\"Greetings, adventurer. I sense the presence of ancient magic...\"")
    print("\"I can reveal the power of mythic items... or restore life to the fallen.\"")
    
    payer = gs.players[0] if gs.players else None
    if not payer:
        return
    
    while True:
        print("\n=== Theron's Services ===")
        print("1) 🔍 Identify Mythic Items (500g each)")
        print("2) ⚡ Revive Fallen Party Members (500g each)")
        print("3) 🚪 Leave")
        
        service_choice = ask("What service do you need? ").strip()
        
        if service_choice == "1":
            wizard_identify_service(gs, payer)
        elif service_choice == "2":
            wizard_revival_service(gs, payer)
        elif service_choice == "3":
            return
        else:
            print("Invalid choice.")

def wizard_identify_service(gs: GameState, payer: Character):
    """Handle mythic item identification service."""
    # Find unidentified mythic items in inventory
    unidentified_mythics = []
    for name, data in payer.inventory.items():
        if data.get("rarity") == "Mythic" and name.startswith("Unidentified "):
            unidentified_mythics.append((name, data))
    
    if not unidentified_mythics:
        print("\n\"I see no unidentified mythic items in your possession.\"")
        print("\"Such items are rarely found - keep adventuring and you may discover some!\"")
        ask("\nPress Enter to continue...")
        return
    
    print(f"\n\"Ah! I can sense {len(unidentified_mythics)} unidentified mythic item(s) in your pack.\"")
    print("\"Identification cost: 500 gold per item.\"")
    print()
    
    # Show unidentified items
    for i, (name, data) in enumerate(unidentified_mythics, 1):
        print(f"{i}) {name} x{data['qty']}")
    print(f"{len(unidentified_mythics) + 1}) Back")
    
    choice = ask("Which item would you like me to identify? ").strip()
    
    try:
        choice_idx = int(choice) - 1
        if choice_idx == len(unidentified_mythics):
            return
        elif 0 <= choice_idx < len(unidentified_mythics):
            identify_mythic_item(gs, payer, unidentified_mythics[choice_idx])
        else:
            print("Invalid choice.")
    except ValueError:
        print("Invalid choice.")

def wizard_revival_service(gs: GameState, payer: Character):
    """Handle party member revival service."""
    # Find dead party members
    dead_members = []
    for player in gs.players:
        if player.hp <= 0:
            dead_members.append(player)
    
    if not dead_members:
        print("\n\"I sense no fallen souls in need of revival.\"")
        print("\"Your party is blessed with good health!\"")
        ask("\nPress Enter to continue...")
        return
    
    print(f"\n\"I can sense {len(dead_members)} fallen soul(s) in need of revival.\"")
    print("\"Revival cost: 500 gold per soul. They will return with 1 HP.\"")
    print()
    
    # Show dead party members
    for i, member in enumerate(dead_members, 1):
        npc_tag = " [NPC]" if member.is_npc else ""
        print(f"{i}) {member.name}{npc_tag} - Level {member.level} {member.character_class}")
    print(f"{len(dead_members) + 1}) Back")
    
    choice = ask("Which soul shall I restore? ").strip()
    
    try:
        choice_idx = int(choice) - 1
        if choice_idx == len(dead_members):
            return
        elif 0 <= choice_idx < len(dead_members):
            revive_party_member(gs, payer, dead_members[choice_idx])
        else:
            print("Invalid choice.")
    except ValueError:
        print("Invalid choice.")

def revive_party_member(gs: GameState, payer: Character, dead_member: Character):
    """Revive a dead party member for 500 gold."""
    # Check if payer has enough gold
    gold = payer.inventory.get("Gold", {"qty": 0})["qty"]
    if gold < 500:
        print("\n\"I'm afraid you need 500 gold for the revival ritual.\"")
        print("\"The forces of death do not yield cheaply...\"")
        ask("Press Enter to continue...")
        return
    
    print(f"\n=== Revival Ritual ===")
    print(f"Reviving: {dead_member.name}")
    print(f"Cost: 500 Gold")
    print(f"You have: {gold} Gold")
    print(f"\nAfter revival, {dead_member.name} will return with 1 HP.")
    
    print("\n1) Yes - Proceed with revival")
    print("2) No - Cancel")
    
    confirm = ask("Proceed with the ritual? ").strip()
    if confirm != "1":
        print("\"Perhaps another time...\"")
        return
    
    # Deduct gold
    payer.inventory["Gold"]["qty"] -= 500
    
    # Revive the party member
    dead_member.hp = 1
    
    print(f"\n✨ Theron begins chanting in an ancient language...")
    print(f"✨ Mystical energies swirl around {dead_member.name}...")
    print(f"✨ A brilliant flash of light fills the room!")
    print(f"\n🌟 {dead_member.name} has been revived! (1 HP)")
    print("\"Welcome back to the realm of the living, adventurer.\"")
    
    # Update GUI if available
    global gui_instance
    if gui_instance:
        gui_instance.update_stats_display(gs)
    
    ask("\nPress Enter to continue...")

def identify_mythic_item(gs: GameState, player: Character, item_tuple):
    """Identify a mythic item for 500 gold."""
    name, data = item_tuple
    
    # Check if player has enough gold
    gold = player.inventory.get("Gold", {"qty": 0})["qty"]
    if gold < 500:
        print("\n\"I'm afraid you need 500 gold for the identification ritual.\"")
        ask("Press Enter to continue...")
        return
    
    # Remove unidentified item
    player.inventory[name]["qty"] -= 1
    if player.inventory[name]["qty"] <= 0:
        del player.inventory[name]
    
    # Deduct gold
    ensure_item(player.inventory, "Gold", "Common", -500)
    
    # Generate actual mythic item (remove "Unidentified " prefix)
    actual_name = name.replace("Unidentified ", "")
    
    # Add identified item
    add_equipment_drop(player, actual_name, "Mythic", 1, level=1)  # Mythic items start at level 1
    
    print(f"\n🔮 Theron begins the identification ritual...")
    print("✨ Ancient runes glow with mystical power...")
    print("⚡ Magical energies swirl around the item...")
    print(f"🌟 The item's true nature is revealed!")
    print()
    print(f"\"Behold! This is truly a {format_item(actual_name, 'Mythic')}!\"")
    print("\"Such power... handle it with great care, adventurer.\"")
    
    ask("\nPress Enter to continue...")

def visit_general_trader(gs: GameState):
    """General trading post - buy/sell any items."""
    print(f"\n💰 === General Trading Post ===")
    print("\"Buy, sell, trade! We deal in all manner of goods!\"")
    
    while True:
        print("\n1) Buy Items")
        print("2) Sell Items") 
        print("3) Back to Market")
        
        choice = ask("What would you like to do? ").strip()
        
        if choice == "1":
            show_merchant_stock(gs, gs.market_stock, "The trading post is empty right now.")
        elif choice == "2":
            payer = gs.players[0] if gs.players else None
            if payer:
                do_sell(gs, payer)
        elif choice == "3":
            return
        else:
            print("Invalid choice.")

def show_merchant_stock(gs: GameState, items_dict: dict, empty_message: str):
    """Display and handle buying from a merchant's specific stock."""
    payer = gs.players[0] if gs.players else None
    if not payer:
        return
        
    if not items_dict:
        print(f"\n{empty_message}")
        ask("Press Enter to continue...")
        return
    
    while True:
        print("\n--- Available Items ---")
        
        # Build sorted items list by rarity
        rarity_order = {"Common": 0, "Uncommon": 1, "Rare": 2, "Epic": 3, "Legendary": 4, "Mythic": 5}
        sorted_items_list = sorted(items_dict.items(), key=lambda x: (rarity_order.get(x[1].get("rarity", "Common"), 99), x[0].lower()))
        
        idxmap = {}
        i = 1
        for name, data in sorted_items_list:
            price = data.get("price", 0)
            qty = data.get("qty", 0)
            rare = data.get("rarity", "Common")
            extra = ""
            
            # Add item-specific information
            stats = get_item_stats(name)
            if stats:
                typ, stat = stats
                if typ == "Weapon":
                    extra = f" (+{stat} dmg)" if stat else " (damage varies)"
                elif typ == "Armor":
                    extra = f" (Armor +{stat})"
                elif typ == "Heal":
                    extra = f" (Heals {stat} HP)"
            else:
                if data.get("type") == "Weapon":
                    base = data.get('base')
                    level = data.get('level', 1)
                    # Calculate total weapon damage using proper damage system
                    weapon_damage = generate_weapon_damage(rare, level)
                    extra = f" Lv.{level} (+{weapon_damage} dmg)"
                elif data.get("type") == "Armor":
                    level = data.get('level', 1)
                    stats = get_armor_stats(name, rare, level)
                    if stats:
                        stat_text = ", ".join([f"+{v} {k}" for k, v in stats.items()])
                        extra = f" Lv.{level} (Armor: {stat_text})"
                    else:
                        # Fallback to old armor display
                        rarity_bonus = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}.get(rare, 1)
                        level_bonus = (level - 1) // 2
                        total_bonus = rarity_bonus + level_bonus
                        extra = f" Lv.{level} (Armor +{total_bonus})"
                elif data.get("type") == "Jewelry":
                    jewelry_type = data.get("jewelry_type", "Ring")
                    level = data.get('level', 1)
                    stats = get_jewelry_stats(name, rare, level)
                    if stats:
                        stat_text = ", ".join([f"+{v} {k}" for k, v in stats.items()])
                        extra = f" Lv.{level} ({jewelry_type}: {stat_text})"
                    else:
                        extra = f" Lv.{level} ({jewelry_type})"
            
            print(f"{i}) {format_item(name, rare)}{extra} — {price}g (stock {qty})")
            idxmap[str(i)] = name
            i += 1
        
        print(f"{i}) Back")
        
        pick = ask("Choose item number to buy (or type amount after a space, e.g. '3 2'): ").strip()
        if pick == str(i):
            return
            
        parts = pick.split()
        if not parts or parts[0] not in idxmap:
            print("Invalid selection.")
            continue
            
        name = idxmap[parts[0]]
        amt = 1
        if len(parts) > 1 and parts[1].isdigit():
            amt = int(parts[1])
        
        buy_item(gs, payer, name, amt)

# --- Simple implementations for missing functions so the game can run ---
def buy_item(gs: GameState, buyer: Character, name: str, amt: int = 1):
    stock = gs.market_stock.get(name)
    if not stock:
        print("Item not available.")
        return
    if stock.get("qty", 0) < amt:
        print("Not enough stock available.")
        return
    
    # Apply charisma discount (5% discount per charisma point)
    base_price = stock["price"] * amt
    discount_percent = min(50, buyer.charisma * 5)  # Max 50% discount
    price = int(base_price * (100 - discount_percent) / 100)
    
    gold = buyer.inventory.get("Gold", {"rarity":"Common","qty":0})["qty"]
    if gold < price:
        print("You don't have enough Gold.")
        return
    
    # Deduct gold
    ensure_item(buyer.inventory, "Gold", "Common", -price)
    # Add item with its stored rarity and level (if equipment)
    rarity = stock.get("rarity", "Common")
    level = stock.get("level", 1)  # Get equipment level from market stock
    
    # For equipment items, use the level-locking system
    if stock.get("type") in ["Weapon", "Armor", "Jewelry"]:
        # Use the equipment drop system to ensure level is locked
        add_equipment_drop(buyer, name, rarity, amt, level)
    else:
        ensure_item(buyer.inventory, name, rarity, amt)
    stock["qty"] -= amt
    if stock["qty"] <= 0:
        del gs.market_stock[name]
    
    if discount_percent > 0:
        print(f"Bought {amt}x {format_item(name, rarity)} for {price}g (saved {base_price - price}g with charisma!).")
    else:
        print(f"Bought {amt}x {format_item(name, rarity)} for {price}g.")

def sell_items_menu(gs: GameState):
    """Dedicated sell items menu accessible from the market."""
    if not gs.players:
        print("No players in game.")
        return
    
    print(f"\n=== Item Selling — General Merchant ===")
    print("The general merchant will buy any items you wish to sell...")
    print()
    
    if len(gs.players) == 1:
        do_sell(gs, gs.players[0])
    else:
        print("Choose which player is selling:")
        for i, p in enumerate(gs.players):
            status = "💀 DEAD" if p.hp <= 0 else f"{p.hp}/{p.max_hp} HP"
            print(f"{i+1}) {p.name} (Lv{p.level}) — {status}")
        print(f"{len(gs.players)+1}) Back")
        
        pick = ask("Choose player: ").strip()
        if pick == str(len(gs.players)+1) or pick.lower() == 'back':
            return
        if not pick.isdigit() or int(pick) < 1 or int(pick) > len(gs.players):
            print("Invalid choice.")
            return
        
        seller = gs.players[int(pick) - 1]
        do_sell(gs, seller)

def do_sell(gs: GameState, seller: Character):
    inv = {k:v for k,v in seller.inventory.items() if k != "Gold"}
    if not inv:
        print("You have nothing to sell.")
        return
        
    while True:
        print("\n=== Quick Sell Options ===")
        print("1) 🚀 Sell All Common Items")
        print("2) 🚀 Sell All Materials") 
        print("3) 🚀 Sell All Items Under 50g")
        print("4) 🚀 Sell All Items Under 100g")
        print("5) 📋 Browse Individual Items")
        print("6) 🔍 Show Inventory Value")
        print("7) ⬅️  Back")
        
        quick_choice = ask("Choose quick sell option (1-7): ").strip()
        
        if quick_choice == '1':
            # Sell all common items
            common_items = {k:v for k,v in seller.inventory.items() if v.get('rarity') == 'Common' and k != 'Gold'}
            if not common_items:
                print("❌ No common items to sell.")
                continue
            total_value = sum(item_sell_value(k, v['rarity']) * v['qty'] for k, v in common_items.items())
            item_count = sum(v['qty'] for v in common_items.values())
            
            print(f"💰 Sell {item_count} common items for {total_value}g total?")
            for name, data in common_items.items():
                per = item_sell_value(name, data['rarity'])
                print(f"  • {format_item(name, data['rarity'])} x{data['qty']} = {per * data['qty']}g")
            
            confirm = ask("Confirm bulk sale? 1) Yes 2) No: ").strip()
            if confirm == '1':
                for name in list(common_items.keys()):
                    del seller.inventory[name]
                ensure_item(seller.inventory, "Gold", "Common", total_value)
                print(f"✅ Sold all common items for {total_value}g!")
                
        elif quick_choice == '2':
            # Sell all materials (items that appear in UPGRADE_MATERIAL_POOLS)
            material_items = {}
            for name, data in seller.inventory.items():
                if name != 'Gold' and is_material(name):
                    material_items[name] = data
                    
            if not material_items:
                print("❌ No materials to sell.")
                continue
                
            total_value = sum(item_sell_value(k, v['rarity']) * v['qty'] for k, v in material_items.items())
            item_count = sum(v['qty'] for v in material_items.values())
            
            print(f"💰 Sell {item_count} materials for {total_value}g total?")
            for name, data in material_items.items():
                per = item_sell_value(name, data['rarity'])
                print(f"  • {format_item(name, data['rarity'])} x{data['qty']} = {per * data['qty']}g")
            
            confirm = ask("Confirm material sale? 1) Yes 2) No: ").strip()
            if confirm == '1':
                for name in list(material_items.keys()):
                    del seller.inventory[name]
                ensure_item(seller.inventory, "Gold", "Common", total_value)
                print(f"✅ Sold all materials for {total_value}g!")
                
        elif quick_choice in ['3', '4']:
            # Sell items under value threshold
            threshold = 50 if quick_choice == '3' else 100
            cheap_items = {}
            for name, data in seller.inventory.items():
                if name != 'Gold':
                    per_value = item_sell_value(name, data['rarity'])
                    if per_value < threshold:
                        cheap_items[name] = data
                        
            if not cheap_items:
                print(f"❌ No items under {threshold}g to sell.")
                continue
                
            total_value = sum(item_sell_value(k, v['rarity']) * v['qty'] for k, v in cheap_items.items())
            item_count = sum(v['qty'] for v in cheap_items.values())
            
            print(f"💰 Sell {item_count} items under {threshold}g each for {total_value}g total?")
            for name, data in cheap_items.items():
                per = item_sell_value(name, data['rarity'])
                print(f"  • {format_item(name, data['rarity'])} x{data['qty']} = {per * data['qty']}g")
            
            confirm = ask(f"Confirm sale of items under {threshold}g? 1) Yes 2) No: ").strip()
            if confirm == '1':
                for name in list(cheap_items.keys()):
                    del seller.inventory[name]
                ensure_item(seller.inventory, "Gold", "Common", total_value)
                print(f"✅ Sold all items under {threshold}g for {total_value}g!")
                
        elif quick_choice == '5':
            # Original individual item selling
            do_individual_sell(gs, seller)
            
        elif quick_choice == '6':
            # Show inventory value
            show_inventory_value(seller)
            
        elif quick_choice == '7':
            return
            
        else:
            print("❌ Invalid choice. Please choose 1-7.")

def is_material(item_name: str) -> bool:
    """Check if an item is a crafting material."""
    for rarity, pools in UPGRADE_MATERIAL_POOLS.items():
        for source, materials in pools.items():
            if item_name in materials:
                return True
    return False

def show_inventory_value(seller: Character):
    """Display total inventory value breakdown."""
    inv = {k:v for k,v in seller.inventory.items() if k != "Gold"}
    if not inv:
        print("❌ No items in inventory.")
        return
        
    total_value = 0
    rarity_totals = {}
    
    print(f"\n💰 {seller.name}'s Inventory Value:")
    print("=" * 50)
    
    for name, data in inv.items():
        per_value = item_sell_value(name, data['rarity'])
        total_item_value = per_value * data['qty']
        total_value += total_item_value
        
        rarity = data['rarity']
        if rarity not in rarity_totals:
            rarity_totals[rarity] = 0
        rarity_totals[rarity] += total_item_value
        
        print(f"• {format_item(name, rarity)} x{data['qty']} = {total_item_value}g ({per_value}g each)")
    
    print("=" * 50)
    print(f"📊 TOTAL VALUE: {total_value}g")
    
    if rarity_totals:
        print("\n📈 Value by Rarity:")
        for rarity in ["Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic"]:
            if rarity in rarity_totals:
                print(f"  {format_item(rarity, rarity)}: {rarity_totals[rarity]}g")

def do_individual_sell(gs: GameState, seller: Character):
    """Original individual item selling system."""
    inv = {k:v for k,v in seller.inventory.items() if k != "Gold"}
    if not inv:
        print("You have nothing to sell.")
        return
    print("\nYour inventory:")
    idxmap = {}
    i = 1
    for name, data in inv.items():
        per = item_sell_value(name, data['rarity'])
        total_value = per * data['qty']
        print(f"{i}) {format_item(name, data['rarity'])} x{data['qty']} — {per}g each (Total: {total_value}g)")
        idxmap[str(i)] = name
        i += 1
    print(f"{i}) Back")
    
    pick = ask("Choose item number to sell, 'all' for everything, or 'back': ").strip().lower()
    
    if pick == str(i) or pick == 'back':
        return
        
    if pick == 'all':
        # Sell everything
        total_value = sum(item_sell_value(k, v['rarity']) * v['qty'] for k, v in inv.items())
        confirm = ask(f"Sell ALL items for {total_value}g? 1) Yes 2) No: ").strip()
        if confirm == '1':
            for name in list(inv.keys()):
                del seller.inventory[name]
            ensure_item(seller.inventory, "Gold", "Common", total_value)
            print(f"✅ Sold everything for {total_value}g!")
        return
        
    if pick not in idxmap:
        print("Invalid selection.")
        return
        
    name = idxmap[pick]
    maxq = seller.inventory[name]["qty"]
    
    # Quick quantity selection
    print(f"Quick sell options for {format_item(name, seller.inventory[name]['rarity'])}:")
    print(f"1) Sell 1 item")
    print(f"2) Sell half ({maxq//2})")
    print(f"3) Sell all ({maxq})")
    print(f"4) Enter custom amount")
    
    qty_choice = ask("Choose quantity option (1-4): ").strip()
    
    if qty_choice == '1':
        amt = 1
    elif qty_choice == '2':
        amt = max(1, maxq // 2)
    elif qty_choice == '3':
        amt = maxq
    elif qty_choice == '4':
        amt_s = ask(f"Amount to sell (1-{maxq}): ").strip()
        if not amt_s.isdigit():
            print("Invalid amount.")
            return
        amt = int(amt_s)
        if amt < 1 or amt > maxq:
            print("Invalid amount.")
            return
    else:
        print("Invalid choice.")
        return
    
    rarity = seller.inventory[name]["rarity"]
    per_price = item_sell_value(name, rarity)
    price = per_price * amt
    
    # Quick confirm for small amounts, detailed for large ones
    if amt == 1:
        confirm = ask(f"Sell 1x {format_item(name, rarity)} for {price}g? (y/n): ").strip().lower()
        if confirm in ['y', 'yes', '1']:
            perform_sale(seller, name, amt, price, rarity)
    else:
        confirm = ask(f"Sell {amt}x {format_item(name, rarity)} for {price}g ({per_price}g each)? 1) Yes 2) No: ").strip()
        if confirm == '1':
            perform_sale(seller, name, amt, price, rarity)

def perform_sale(seller: Character, name: str, amt: int, price: int, rarity: str):
    """Execute the actual sale transaction."""
    seller.inventory[name]["qty"] -= amt
    if seller.inventory[name]["qty"] <= 0:
        del seller.inventory[name]
    ensure_item(seller.inventory, "Gold", "Common", price)
    print(f"✅ Sold {amt}x {format_item(name, rarity)} for {price}g.")

def get_material_rarity(material_name: str) -> str:
    """Determine the rarity tier of a material based on UPGRADE_MATERIAL_POOLS."""
    for rarity, pools in UPGRADE_MATERIAL_POOLS.items():
        for source, materials in pools.items():
            if material_name in materials:
                return rarity
    return "Common"  # Default fallback

def blacksmith(gs: GameState):
    print("\n=== Blacksmith ===")
    print("\"Welcome to my forge! I can craft items, upgrade your gear, or sell you what I have in stock.\"")
    
    if not gs.daily_recipes:
        generate_blacksmith_recipes(gs)
    
    # Generate blacksmith shop inventory if not exists
    if not hasattr(gs, 'blacksmith_shop') or not gs.blacksmith_shop:
        generate_blacksmith_shop(gs)
    
    while True:
        print(f"\n=== Blacksmith Services ===")
        print("1) 🛒 Browse Shop (Buy weapons, armor, rings, necklaces)")
        print("2) ⚒️  Crafting & Upgrades (Craft recipes & upgrade equipment)")  
        print("3) 🚪 Leave Blacksmith")
        
        choice = ask("What service do you need? ").strip()
        
        if choice == "1":
            blacksmith_shop_menu(gs)
        elif choice == "2":
            blacksmith_crafting_menu(gs)
        elif choice == "3":
            return
        else:
            print("Invalid choice.")

def blacksmith_shop_menu(gs: GameState):
    """Handle the blacksmith's shop where players can buy items."""
    print(f"\n🛒 === Blacksmith Shop ===")
    print("\"Here's what I have forged and ready for sale!\"")
    
    show_merchant_stock(gs, gs.blacksmith_shop, "I don't have anything in stock right now. Check back tomorrow!")

def blacksmith_crafting_menu(gs: GameState):
    """Handle crafting recipes and equipment upgrades."""
    print(f"\n⚒️ === Crafting & Upgrades ===")
    print("\"I can craft items from materials or upgrade your existing equipment!\"")

    # Helper functions for upgrades
    def _player_gold(p: Character) -> int:
        return p.inventory.get("Gold", {"qty":0})["qty"]

    def upgrade_weapon(p: Character):
        w = p.gear.get('Weapon')
        if not w:
            print("You have no weapon equipped to upgrade.")
            return
            
        # Generate random requirements for this upgrade
        requirements = generate_upgrade_requirements("Weapon", w.rarity)
        if requirements is None:
            print("Your weapon is already at the highest quality (Mythic)!")
            return
            
        gold_cost = calculate_upgrade_gold_cost(w.level, w.rarity)
        materials_needed = requirements["materials"]
        
        # Determine new rarity - Limited upgrade paths (2 rarity levels max)
        rarity_upgrades = {
            'Common': 'Rare',        # Common can upgrade to Rare (skip Uncommon)
            'Uncommon': 'Epic',      # Uncommon can upgrade to Epic (skip Rare) 
            'Rare': 'Legendary',     # Rare can upgrade to Legendary
            'Epic': 'Legendary'      # Epic can upgrade to Legendary
            # Legendary cannot upgrade (Mythic items only from enemy drops/chests)
        }
        new_rarity = rarity_upgrades.get(w.rarity)
        if not new_rarity:
            if w.rarity == 'Legendary':
                print("Legendary weapons cannot be upgraded! Mythic items can only be found from enemy drops or chests.")
            else:
                print("Your weapon is already at maximum upgradeable rarity!")
            return
            
        # Calculate damage bonus change
        rarity_bonuses = {'Common': 1, 'Uncommon': 2, 'Rare': 3, 'Epic': 4, 'Legendary': 5, 'Mythic': 6}
        cur_bonus = rarity_bonuses.get(w.rarity, 1)
        new_bonus = rarity_bonuses.get(new_rarity, cur_bonus)
        
        # Display upgrade info
        print(f"Upgrade {format_item(w.name, w.rarity)} → {format_item(w.name, new_rarity)}")
        print(f"Cost: {gold_cost} Gold")
        print("Required Materials (randomly selected):")
        for mat_name, qty in materials_needed.items():
            have_qty = 0
            for rarity in p.inventory:
                if mat_name in p.inventory[rarity]:
                    have_qty += p.inventory[rarity][mat_name]
            status = "✓" if have_qty >= qty else "✗"
            mat_rarity = get_material_rarity(mat_name)
            colored_mat = format_item(mat_name, mat_rarity)
            print(f"  {status} {colored_mat}: {have_qty}/{qty}")
        print(f"Damage bonus will increase from +{cur_bonus} to +{new_bonus}")
        
        # Check resources - use player's individual inventory 
        # (assuming materials and gold are managed per player or via shared system)
        gold_available = _player_gold(p)
        if gold_available < gold_cost:
            print(f"❌ Not enough Gold (need {gold_cost}g, have {gold_available}g)")
            return
            
        # Check if player has enough materials in their inventory
        missing_materials = []
        for mat_name, qty_needed in materials_needed.items():
            have_qty = p.inventory.get(mat_name, {"qty":0})["qty"]
            if have_qty < qty_needed:
                missing_materials.append(f"{mat_name} ({have_qty}/{qty_needed})")
                
        if missing_materials:
            print(f"❌ Missing materials: {', '.join(missing_materials)}")
            print("💡 Tip: Gather materials from quests, market, or other party members!")
            return
            
        print("1) Yes - Proceed with upgrade")
        print("2) No - Cancel")
        confirm = choice_1to5("Proceed with upgrade? Choose 1-2: ").strip()
        if confirm != '1':
            print("Upgrade cancelled.")
            return
            
        # Deduct gold
        ensure_item(p.inventory, "Gold", "Common", -gold_cost)
        
        # Deduct materials (search through all rarities)
        for mat_name, qty_needed in materials_needed.items():
            remaining = qty_needed
            for rarity in ["Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic"]:
                if remaining <= 0:
                    break
                if rarity in p.inventory and mat_name in p.inventory[rarity]:
                    available = p.inventory[rarity][mat_name]
                    deduct = min(available, remaining)
                    p.inventory[rarity][mat_name] -= deduct
                    if p.inventory[rarity][mat_name] <= 0:
                        del p.inventory[rarity][mat_name]
                    remaining -= deduct
                    
        # Perform upgrade
        w.rarity = new_rarity
        p.weapon_rarity = new_rarity
        print(f"✅ Upgraded weapon to {format_item(w.name, new_rarity)}!")
        print(f"Spent {gold_cost}g and materials. Damage bonus increased by +{new_bonus-cur_bonus}.")

    def upgrade_armor(p: Character):
        a = p.gear.get('Armor')
        if not a:
            print("You have no armor equipped to upgrade.")
            return
            
        # Generate random requirements for this upgrade
        requirements = generate_upgrade_requirements("Armor", a.rarity)
        if requirements is None:
            print("Your armor is already at the highest quality (Mythic)!")
            return
            
        gold_cost = calculate_upgrade_gold_cost(a.level, a.rarity)
        materials_needed = requirements["materials"]
        
        # Determine new rarity - Limited upgrade paths (2 rarity levels max)
        rarity_upgrades = {
            'Common': 'Rare',        # Common can upgrade to Rare (skip Uncommon)
            'Uncommon': 'Epic',      # Uncommon can upgrade to Epic (skip Rare)
            'Rare': 'Legendary',     # Rare can upgrade to Legendary  
            'Epic': 'Legendary'      # Epic can upgrade to Legendary
            # Legendary cannot upgrade (Mythic items only from enemy drops/chests)
        }
        new_rarity = rarity_upgrades.get(a.rarity)
        if not new_rarity:
            if a.rarity == 'Legendary':
                print("Legendary armor cannot be upgraded! Mythic items can only be found from enemy drops or chests.")
            else:
                print("Your armor is already at maximum upgradeable rarity!")
            return
            
        # Calculate armor bonus change
        current_armor = armor_bonus_for(p)
        # Simulate new armor value (current + 1 for next rarity tier)
        new_armor_value = current_armor + 1
        
        # Display upgrade info
        print(f"Upgrade {format_item(a.name, a.rarity)} → {format_item(a.name, new_rarity)}")
        print(f"Cost: {gold_cost} Gold")
        print("Required Materials (randomly selected):")
        for mat_name, qty in materials_needed.items():
            have_qty = 0
            for rarity in p.inventory:
                if mat_name in p.inventory[rarity]:
                    have_qty += p.inventory[rarity][mat_name]
            status = "✓" if have_qty >= qty else "✗"
            mat_rarity = get_material_rarity(mat_name)
            colored_mat = format_item(mat_name, mat_rarity)
            print(f"  {status} {colored_mat}: {have_qty}/{qty}")
        print(f"Armor rating will increase from +{current_armor} to +{new_armor_value}")
        
        # Check resources - use player's individual inventory
        gold_available = _player_gold(p)
        if gold_available < gold_cost:
            print(f"❌ Not enough Gold (need {gold_cost}g, have {gold_available}g)")
            return
            
        # Check if player has enough materials in their inventory
        missing_materials = []
        for mat_name, qty_needed in materials_needed.items():
            have_qty = p.inventory.get(mat_name, {"qty":0})["qty"]
            if have_qty < qty_needed:
                missing_materials.append(f"{mat_name} ({have_qty}/{qty_needed})")
                
        if missing_materials:
            print(f"❌ Missing materials: {', '.join(missing_materials)}")
            print("💡 Tip: Gather materials from quests, market, or other party members!")
            return
            
        print("1) Yes - Proceed with upgrade")
        print("2) No - Cancel")
        confirm = choice_1to5("Proceed with upgrade? Choose 1-2: ").strip()
        if confirm != '1':
            print("Upgrade cancelled.")
            return
            
        # Deduct gold
        ensure_item(p.inventory, "Gold", "Common", -gold_cost)
        
        # Deduct materials (search through all rarities)
        for mat_name, qty_needed in materials_needed.items():
            remaining = qty_needed
            for rarity in ["Common", "Uncommon", "Rare", "Epic", "Legendary", "Mythic"]:
                if remaining <= 0:
                    break
                if rarity in p.inventory and mat_name in p.inventory[rarity]:
                    available = p.inventory[rarity][mat_name]
                    deduct = min(available, remaining)
                    p.inventory[rarity][mat_name] -= deduct
                    if p.inventory[rarity][mat_name] <= 0:
                        del p.inventory[rarity][mat_name]
                    remaining -= deduct
                    
        # Perform upgrade
        a.rarity = new_rarity
        p.armor = armor_bonus_for(p)
        print(f"✅ Upgraded armor to {format_item(a.name, new_rarity)}!")
        print(f"Spent {gold_cost}g and materials. Armor rating is now +{p.armor}.")

    def upgrade_armor_level(p: Character):
        """Upgrade armor level - increases armor's stat bonuses for gold only."""
        armor = p.gear.get('Armor')
        if not armor:
            print("You have no armor equipped to upgrade.")
            return
        
        if armor.level >= 20:
            print("Your armor is already at maximum level (20).")
            return
        
        # Calculate cost based on current armor level using new system
        armor_cost = calculate_upgrade_gold_cost(armor.level, armor.rarity)
        gold_available = _player_gold(p)
        
        # Display current armor stats
        current_stats = ""
        if hasattr(armor, 'stat_bonus') and armor.stat_bonus:
            stat_strs = []
            for stat, bonus in armor.stat_bonus.items():
                stat_strs.append(f"+{bonus} {stat}")
            current_stats = " (" + ", ".join(stat_strs) + ")"
        
        # Calculate new stats after upgrade (increase all stats by 1)
        new_stat_bonus = {}
        if hasattr(armor, 'stat_bonus') and armor.stat_bonus:
            new_stat_bonus = {stat: bonus + 1 for stat, bonus in armor.stat_bonus.items()}
        else:
            # If no existing stat bonus, give a basic +1 to a random stat based on rarity
            new_stat_bonus = {"strength": 1}  # Default fallback
        
        new_stats = ""
        if new_stat_bonus:
            stat_strs = []
            for stat, bonus in new_stat_bonus.items():
                stat_strs.append(f"+{bonus} {stat}")
            new_stats = " (" + ", ".join(stat_strs) + ")"
        
        # Display upgrade info
        print(f"\n=== Armor Level Upgrade ===")
        print(f"Armor: {format_item(armor.name, armor.rarity)} Level {armor.level}")
        print(f"Current Stats: Level {armor.level}{current_stats}")
        print(f"After Upgrade: Level {armor.level + 1}{new_stats}")
        print(f"Cost: {armor_cost} Gold (no materials needed)")
        
        if gold_available < armor_cost:
            print(f"❌ Not enough Gold (need {armor_cost}g, have {gold_available}g)")
            return
        
        print("\n1) Yes - Upgrade armor level (improve stats)")
        print("2) No - Cancel")
        
        choice = ask("Choose 1-2: ").strip()
        if choice != "1":
            print("Armor upgrade cancelled.")
            return
        
        # Perform upgrade
        ensure_item(p.inventory, "Gold", "Common", -armor_cost)
        armor.level += 1
        
        # Update armor stat bonuses
        if hasattr(armor, 'stat_bonus') and armor.stat_bonus:
            armor.stat_bonus = new_stat_bonus
        else:
            armor.stat_bonus = new_stat_bonus
        
        print(f"✅ Upgraded {format_item(armor.name, armor.rarity)} to Level {armor.level}!")
        print(f"Spent {armor_cost}g. New stats: {new_stats}")

    def upgrade_weapon_level(p: Character):
        """Upgrade weapon level using gold only."""
        w = p.gear.get('Weapon')
        if not w:
            print("You have no weapon equipped to upgrade.")
            return
        
        if w.level >= 20:
            print("Your weapon is already at maximum level (20)!")
            return
        
        # Calculate upgrade cost
        gold_cost = calculate_weapon_level_upgrade_cost(w.level, w.rarity)
        gold_available = _player_gold(p)
        
        # Show current weapon stats
        current_damage = weapon_bonus_for(p)
        
        # Calculate new damage (simulate level-up)
        new_level = w.level + 1
        if w.rarity == 'Common':
            damage_gain = 1  # Always +1
        elif w.rarity == 'Uncommon':
            damage_gain = random.randint(1, 2)  # +1-2
        elif w.rarity == 'Rare':
            damage_gain = random.randint(1, 3)  # +1-3
        elif w.rarity == 'Epic':
            damage_gain = random.randint(2, 3)  # +2-3
        elif w.rarity == 'Legendary':
            damage_gain = random.randint(2, 4)  # +2-4
        elif w.rarity == 'Mythic':
            damage_gain = 6  # Always +6
        else:
            damage_gain = 1
        
        new_damage = current_damage + damage_gain
        
        # Display upgrade info
        print(f"\n=== Weapon Level Upgrade ===")
        print(f"Weapon: {format_item(w.name, w.rarity)} Level {w.level}")
        print(f"Current Damage: +{current_damage}")
        print(f"New Level: {new_level}")
        print(f"New Damage: +{new_damage} (+{damage_gain} increase)")
        print(f"Cost: {gold_cost} Gold")
        
        if gold_available < gold_cost:
            print(f"❌ Not enough Gold (need {gold_cost}g, have {gold_available}g)")
            return
        
        print("\n1) Yes - Upgrade weapon level")
        print("2) No - Cancel")
        confirm = choice_1to5("Proceed with upgrade? Choose 1-2: ").strip()
        if confirm != '1':
            print("Upgrade cancelled.")
            return
        
        # Deduct gold
        ensure_item(p.inventory, "Gold", "Common", -gold_cost)
        
        # Perform upgrade
        w.level = new_level
        w.level_damage = new_damage
        
        print(f"✅ Upgraded {format_item(w.name, w.rarity)} to Level {new_level}!")
        print(f"Spent {gold_cost}g. Damage increased from +{current_damage} to +{new_damage}!")

    print("Available actions:")
    i = 1
    idx = {}
    print(f"{i}) Upgrade Equipment (Weapon rarity upgrade / Armor level upgrade)")
    idx[str(i)] = ("__upgrade__", None, None)
    i += 1
    print("\nAvailable recipes:")
    for rarity in ["Common","Uncommon","Rare","Epic","Legendary","Mythic"]:
        recs = gs.daily_recipes.get(rarity, {})
        for name, mats in recs.items():
            extra = ""
            stats = get_item_stats(name)
            if stats:
                typ, stat = stats
                if typ == "Weapon":
                    if stat:
                        # For blacksmith crafted items, assume level 1
                        weapon_damage = generate_weapon_damage(rarity, 1)
                        extra = f" (+{weapon_damage} dmg)"
                    else:
                        extra = f" (damage varies)"
                elif typ == "Armor":
                    extra = f" (Armor: +{stat})"
                else:
                    extra = ""
            else:
                # fallback heuristics if no exact mapping present
                inferred = None
                for wb in WEAPON_BASE_DICE.keys():
                    if wb.lower() in name.lower() or name.lower().endswith(wb.lower()):
                        inferred = ("Weapon", wb)
                        break
                if inferred is None:
                    if any(tok in name for tok in ["Armor","Cloak","Vestments","Shield","Helmet","Mail","Plate","Armor"]):
                        inferred = ("Armor", None)
                if inferred:
                    if inferred[0] == "Weapon":
                        # For blacksmith crafted items, assume level 1
                        weapon_damage = generate_weapon_damage(rarity, 1)
                        extra = f" (+{weapon_damage} dmg)"
                    else:
                        extra = f" (Armor: value varies)"
            # Color-code the required materials with their rarity
            colored_requirements = []
            for k, v in mats.items():
                mat_rarity = get_material_rarity(k)
                colored_mat = format_item(k, mat_rarity)
                colored_requirements.append(f"{colored_mat} x{v}")
            requirements_str = ', '.join(colored_requirements)
            print(f"{i}) {format_item(name, rarity)}{extra} - requires: {requirements_str}")
            idx[str(i)] = (name, rarity, mats)
            i += 1
    print(f"{i}) Back")
    pick = ask("Choose action or recipe number to craft: ").strip()
    if pick == str(i) or pick.lower() == 'back':
        return
    if pick not in idx:
        print("Invalid selection.")
        return
    sel = idx[pick]
    if sel[0] == "__upgrade__":
        # Player selection for upgrades - show all party members
        if len(gs.players) > 1:
            print("\nWhich party member wants to upgrade equipment?")
            for i, player in enumerate(gs.players, 1):
                # Show if they have equipment to upgrade
                weapon = player.gear.get("Weapon")
                armor = player.gear.get("Armor")
                upgradeable = []
                if weapon and weapon.rarity != "Mythic":
                    upgradeable.append("weapon")
                if armor and armor.rarity != "Mythic":
                    upgradeable.append("armor")
                
                status = f"({', '.join(upgradeable)} upgradeable)" if upgradeable else "(nothing to upgrade)"
                npc_tag = " [NPC]" if player.is_npc else ""
                print(f"{i}) {player.name}{npc_tag} {status}")
            
            choice = choice_1to5(f"Choose 1-{len(gs.players)}: ")
            try:
                p = gs.players[int(choice) - 1]
            except (ValueError, IndexError):
                print("Invalid selection.")
                return
        else:
            p = gs.players[0]
        
        # Show upgrade requirements for each option
        w = p.gear.get('Weapon')
        armor = p.gear.get('Armor')
        
        print(f"\n{p.name}'s Upgrade Menu:")
        
        # Option 1: Weapon Rarity Upgrade
        if w and w.rarity != 'Legendary':
            requirements = generate_upgrade_requirements("Weapon", w.rarity)
            if requirements:
                gold_cost = calculate_upgrade_gold_cost(w.level, w.rarity)
                material_count = len(requirements["materials"])
                print(f"1) Upgrade Weapon Rarity (Need: {gold_cost}g + {material_count} materials)")
            else:
                print("1) Upgrade Weapon Rarity (Max level reached)")
        else:
            if not w:
                print("1) Upgrade Weapon Rarity (No weapon equipped)")
            else:
                print("1) Upgrade Weapon Rarity (Legendary cannot upgrade)")
        
        # Option 2: Weapon Level Upgrade  
        if w and w.level < 20:
            level_cost = calculate_weapon_level_upgrade_cost(w.level, w.rarity)
            print(f"2) Upgrade Weapon Level (Need: {level_cost}g only)")
        else:
            if not w:
                print("2) Upgrade Weapon Level (No weapon equipped)")
            else:
                print("2) Upgrade Weapon Level (Max level 20 reached)")
        
        # Option 3: Armor Level Upgrade
        if armor:
            armor_cost = calculate_upgrade_gold_cost(armor.level, armor.rarity)
            print(f"3) Upgrade Armor Level (Need: {armor_cost}g only)")
        else:
            print("3) Upgrade Armor Level (No armor equipped)")
        
        print("4) Back")
        up = ask("Choose 1-4: ").strip()
        if up == '1':
            upgrade_weapon(p)
        elif up == '2':
            upgrade_weapon_level(p)
        elif up == '3':
            upgrade_armor_level(p)
        else:
            print("Returning to blacksmith.")
        return
    name, rarity, mats = sel
    # Check materials across shared or player inventories (use first player for simplicity)
    inv = gs.players[0].inventory
    for mat, needed in mats.items():
        if inv.get(mat, {"qty":0})["qty"] < needed:
            print(f"Missing materials: {mat}")
            return
    # Consume materials
    for mat, needed in mats.items():
        inv[mat]["qty"] -= needed
        if inv[mat]["qty"] <= 0:
            del inv[mat]
    ensure_item(inv, name, rarity, 1)
    print(f"Crafted {format_item(name, rarity)}!")
    
    print("Available actions:")
    i = 1
    idx = {}
    print(f"{i}) Upgrade Equipment (Weapon rarity upgrade / Armor level upgrade)")
    idx[str(i)] = ("__upgrade__", None, None)
    i += 1
    print("\nAvailable recipes:")
    for rarity in ["Common","Uncommon","Rare","Epic","Legendary","Mythic"]:
        recs = gs.daily_recipes.get(rarity, {})
        for name, mats in recs.items():
            extra = ""
            stats = get_item_stats(name)
            if stats:
                typ, stat = stats
                if typ == "Weapon":
                    if stat:
                        # For blacksmith crafted items, assume level 1
                        weapon_damage = generate_weapon_damage(rarity, 1)
                        extra = f" (+{weapon_damage} dmg)"
                    else:
                        extra = f" (damage varies)"
                elif typ == "Armor":
                    level = 1  # Crafted items start at level 1
                    armor_stats = get_armor_stats(name, rarity, level)
                    if armor_stats:
                        stat_text = ", ".join([f"+{v} {k}" for k, v in armor_stats.items()])
                        extra = f" ({stat_text})"
                    else:
                        extra = f" (Armor: +{stat})"
                else:
                    extra = ""
            else:
                # fallback heuristics if no exact mapping present
                inferred = None
                for wb in WEAPON_BASE_DICE.keys():
                    if wb.lower() in name.lower() or name.lower().endswith(wb.lower()):
                        inferred = ("Weapon", wb)
                        break
                if inferred is None:
                    if any(tok in name for tok in ["Armor","Cloak","Vestments","Shield","Helmet","Mail","Plate","Armor"]):
                        inferred = ("Armor", None)
                    elif any(tok in name for tok in ["Ring","Band","Necklace","Chain","Pendant","Amulet"]):
                        inferred = ("Jewelry", None)
                if inferred:
                    if inferred[0] == "Weapon":
                        # For blacksmith crafted items, assume level 1
                        weapon_damage = generate_weapon_damage(rarity, 1)
                        extra = f" (+{weapon_damage} dmg)"
                    elif inferred[0] == "Armor":
                        level = 1  # Crafted items start at level 1
                        armor_stats = get_armor_stats(name, rarity, level)
                        if armor_stats:
                            stat_text = ", ".join([f"+{v} {k}" for k, v in armor_stats.items()])
                            extra = f" ({stat_text})"
                        else:
                            extra = f" (Armor: value varies)"
                    elif inferred[0] == "Jewelry":
                        level = 1  # Crafted items start at level 1
                        jewelry_stats = get_jewelry_stats(name, rarity, level)
                        if jewelry_stats:
                            stat_text = ", ".join([f"+{v} {k}" for k, v in jewelry_stats.items()])
                            extra = f" ({stat_text})"
                        else:
                            extra = f" (stat bonus varies)"
            # Color-code the required materials with their rarity
            colored_requirements = []
            for k, v in mats.items():
                mat_rarity = get_material_rarity(k)
                colored_mat = format_item(k, mat_rarity)
                colored_requirements.append(f"{colored_mat} x{v}")
            requirements_str = ', '.join(colored_requirements)
            print(f"{i}) {format_item(name, rarity)}{extra} - requires: {requirements_str}")
            idx[str(i)] = (name, rarity, mats)
            i += 1
    print(f"{i}) Back")
    pick = ask("Choose action or recipe number to craft: ").strip()
    if pick == str(i) or pick.lower() == 'back':
        return
    if pick not in idx:
        print("Invalid selection.")
        return
    sel = idx[pick]
    if sel[0] == "__upgrade__":
        # Player selection for upgrades - show all party members
        if len(gs.players) > 1:
            print("\nWhich party member wants to upgrade equipment?")
            for i, player in enumerate(gs.players, 1):
                # Show if they have equipment to upgrade
                weapon = player.gear.get("Weapon")
                armor = player.gear.get("Armor")
                upgradeable = []
                if weapon and weapon.rarity != "Mythic":
                    upgradeable.append("weapon")
                if armor and armor.rarity != "Mythic":
                    upgradeable.append("armor")
                
                status = f"({', '.join(upgradeable)} upgradeable)" if upgradeable else "(nothing to upgrade)"
                npc_tag = " [NPC]" if player.is_npc else ""
                print(f"{i}) {player.name}{npc_tag} {status}")
            
            choice = choice_1to5(f"Choose 1-{len(gs.players)}: ")
            try:
                p = gs.players[int(choice) - 1]
            except (ValueError, IndexError):
                print("Invalid selection.")
                return
        else:
            p = gs.players[0]
        
        # Show upgrade requirements for each option
        w = p.gear.get('Weapon')
        armor = p.gear.get('Armor')
        
        print(f"\n{p.name}'s Upgrade Menu:")
        
        # Option 1: Weapon Rarity Upgrade
        if w and w.rarity != 'Legendary':
            requirements = generate_upgrade_requirements("Weapon", w.rarity)
            if requirements:
                gold_cost = calculate_upgrade_gold_cost(w.level, w.rarity)
                material_count = len(requirements["materials"])
                print(f"1) Upgrade Weapon Rarity (Need: {gold_cost}g + {material_count} materials)")
            else:
                print("1) Upgrade Weapon Rarity (Max level reached)")
        else:
            if not w:
                print("1) Upgrade Weapon Rarity (No weapon equipped)")
            else:
                print("1) Upgrade Weapon Rarity (Legendary cannot upgrade)")
        
        # Option 2: Weapon Level Upgrade  
        if w and w.level < 20:
            level_cost = calculate_weapon_level_upgrade_cost(w.level, w.rarity)
            print(f"2) Upgrade Weapon Level (Need: {level_cost}g only)")
        else:
            if not w:
                print("2) Upgrade Weapon Level (No weapon equipped)")
            else:
                print("2) Upgrade Weapon Level (Max level 20 reached)")
        
        # Option 3: Armor Level Upgrade
        if armor:
            armor_cost = calculate_upgrade_gold_cost(armor.level, armor.rarity)
            print(f"3) Upgrade Armor Level (Need: {armor_cost}g only)")
        else:
            print("3) Upgrade Armor Level (No armor equipped)")
        
        print("4) Back")
        up = ask("Choose 1-4: ").strip()
        if up == '1':
            upgrade_weapon(p)
        elif up == '2':
            upgrade_weapon_level(p)
        elif up == '3':
            upgrade_armor_level(p)
        else:
            print("Returning to crafting menu.")
        return
    name, rarity, mats = sel
    # Check materials across shared or player inventories (use first player for simplicity)
    inv = gs.players[0].inventory
    for mat, needed in mats.items():
        if inv.get(mat, {"qty":0})["qty"] < needed:
            print(f"Missing materials: {mat}")
            return
    # Consume materials
    for mat, needed in mats.items():
        inv[mat]["qty"] -= needed
        if inv[mat]["qty"] <= 0:
            del inv[mat]
    ensure_item(inv, name, rarity, 1)
    print(f"Crafted {format_item(name, rarity)}!")

def questboard(gs: GameState):
    print("\n=== Questboard ===")
    if not gs.daily_quests:
        generate_quests(gs)
    for i, q in enumerate(gs.daily_quests, start=1):
        print(f"{i}) {q['name']} (Recommended level {q['rec']})")
    next_idx = len(gs.daily_quests) + 1
    print(f"{next_idx}) Back")
    pick = ask("Choose a quest or option: ").strip()
    if not pick.isdigit():
        return
    idx = int(pick)
    if idx == next_idx:
        return

    if 1 <= idx <= len(gs.daily_quests):
        q = gs.daily_quests[idx-1]
        print(f"You accept: {q['name']}.")
        # Build enemy list from quest data
        enemies = []
        for name, hp, count in q.get('enemies', []):
            for _ in range(count):
                # include an enemy level based on the quest recommendation and attach a damage die
                lvl = q.get('rec', 1)
                enemies.append({'name': name, 'hp': hp, 'max_hp': hp, 'level': lvl, 'dmg': enemy_damage_for(name, lvl)})

        # Start combat
        result = start_combat(gs, gs.players, enemies)
        if result == 'victory':
            # reward: gold and xp scaled by quest rec (buffed)
            gold_reward = q.get('rec', 1) * 25
            xp_reward = q.get('rec', 1) * 60
            
            # Distribute rewards to all players
            if gs.shared_inventory:
                # Shared inventory: give full gold to first player, XP to all
                ensure_item(gs.players[0].inventory, 'Gold', 'Common', gold_reward)
                print(f"Quest complete! Party gained {gold_reward} gold.")
            else:
                # Separate inventories: split gold equally among all players
                gold_per_player = gold_reward // len(gs.players)
                for player in gs.players:
                    ensure_item(player.inventory, 'Gold', 'Common', gold_per_player)
                print(f"Quest complete! Each player gained {gold_per_player} gold.")
            
            # All players get XP
            for player in gs.players:
                award_xp(player, gs, xp_reward)
            print(f"All party members gained {xp_reward} XP!")
            # Loot drops from each enemy (use highest player wisdom)
            surviving_players = [pl for pl in gs.players if pl.hp > 0]
            max_wisdom = max(pl.wisdom for pl in surviving_players) if surviving_players else 10
            for enemy in enemies:
                enemy_level = enemy.get('level', 1)  # Default to level 1 if not specified
                drop = enemy_loot_drop(enemy['name'], gs, enemy_level, max_wisdom)
                if drop:
                    ensure_item(gs.players[0].inventory, drop['name'], drop['rarity'], 1)
                    print(f"You looted: {format_item(drop['name'], drop['rarity'])} from {enemy['name']}")
            gs.completed_quest_today = True
        else:
            handle_party_defeat(gs)

def handle_party_defeat(gs: GameState):
    """Handle party defeat based on difficulty setting."""
    print("You were defeated!")
    
    if gs.difficulty == 'easy':
        # Easy mode: Heal all players to full health
        print("Easy mode: All party members return to full health!")
        for player in gs.players:
            player.hp = player.max_hp
        print("Return to town.")
        
    elif gs.difficulty == 'hard':
        # Hard mode: Heal all players to full health and lose half gold
        print("Hard mode: All party members return to full health, but lose half their gold!")
        for player in gs.players:
            player.hp = player.max_hp
            gold = player.inventory.get('Gold', {'qty':0})['qty']
            loss = gold // 2
            ensure_item(player.inventory, 'Gold', 'Common', -loss)
            if loss > 0:
                print(f"{player.name} lost {loss}g due to defeat.")
        print("Return to town.")
        
    elif gs.difficulty == 'impossible':
        # Impossible mode: Game over - restart completely
        print("Impossible mode: GAME OVER!")
        print("The adventure ends here. Starting a new game...")
        restart_game(gs)

def restart_game(gs: GameState):
    """Completely restart the game for impossible mode death."""
    # Reset the game state completely
    new_gs = GameState()
    # Copy the new state to current state
    gs.players = new_gs.players
    gs.market_stock = new_gs.market_stock
    gs.daily_recipes = new_gs.daily_recipes
    gs.daily_quests = new_gs.daily_quests
    gs.quest_board = new_gs.quest_board
    gs.completed_quest_today = new_gs.completed_quest_today
    gs.shared_inventory = new_gs.shared_inventory
    gs.difficulty = new_gs.difficulty
    gs.day = new_gs.day
    
    # Start new game setup
    print("\n" + "="*50)
    print("STARTING NEW GAME")
    print("="*50)
    
    # Run the complete setup sequence
    pick_dice(gs)
    pick_color(gs)
    human_count, npc_count = pick_party(gs)
    pick_difficulty(gs)
    pick_players_and_inventory(gs, human_count, npc_count)
    refresh_daily(gs)
    
    # Give starting gold to players
    if gs.players:
        if gs.shared_inventory:
            if "Gold" not in gs.players[0].inventory:
                ensure_item(gs.players[0].inventory, "Gold", "Common", 100)
        else:
            for p in gs.players:
                if not p.is_npc and "Gold" not in p.inventory:
                    ensure_item(p.inventory, "Gold", "Common", 100)
    
    print("\nGame restarted — entering town.")

def _roll_for_rarity() -> str:
    """Roll for rarity in daily activities (fishing, gathering, hunting). 
    Mythic items excluded - only available from enemy drops."""
    r = roll_dice(100)  # Using d100 for better distribution
    if r <= 60:         # 60% chance
        return "Common"
    elif r <= 80:       # 20% chance
        return "Uncommon"
    elif r <= 95:       # 15% chance
        return "Rare"
    elif r <= 99:       # 4% chance
        return "Epic"
    else:               # 1% chance (0.98% + 0.02% for mythic in combat)
        return "Legendary"


def weapon_die_for(player: Character) -> int:
    # Determine base die from equipped weapon if available
    w = player.gear.get('Weapon')
    if w and w.weapon_base:
        return WEAPON_BASE_DICE.get(w.weapon_base, 6)
    # Fallback based on class
    cls_die = {
        'Fighter':8,'Barbarian':10,'Rogue':8,'Ranger':8,'Wizard':6,'Sorcerer':8,'Warlock':8,'Cleric':8,'Druid':6,
        'Paladin':8,'Monk':6,'Bard':6,'Artificer':8,'Monk':6
    }
    return cls_die.get(player.cls, 6)


def compute_player_damage(player: Character, gs: GameState, attack_index: int = 0, attack_roll: int = 0) -> Tuple[int,str]:
    # Return (damage, description). Uses player_or_gm_roll so PLAYER dice mode can input rolls.
    # If the chosen attack explicitly lists dice (e.g. 'Thunder Gauntlet (1d8)'), use that.
    attack_str = None
    if 0 <= attack_index < len(player.attacks):
        attack_str = player.attacks[attack_index]

    # default: use class default die when attack doesn't specify NdM
    dice_count = 1
    dice_sides = class_default_die(player)

    if attack_str:
        # try to parse NdM inside parentheses
        m = re.search(r"\((\d+)d(\d+)\)", attack_str)
        if m:
            dice_count = int(m.group(1))
            dice_sides = int(m.group(2))

    # Weapon bonus based on equipped weapon rarity
    weapon_flat = weapon_bonus_for(player)

    # Roll dice_count times (prompting for each die if PLAYER mode, but NPCs always auto-roll)
    rolls = []
    for i in range(dice_count):
        if dice_count == 1:
            label = (attack_str or 'weapon') + ' damage'
        else:
            label = f"{attack_str or 'weapon'} damage ({i+1}/{dice_count})"
        
        # NPCs always roll automatically, humans follow dice mode
        if getattr(player, 'is_npc', False):
            v = roll_dice(dice_sides)
            print_combat_message(f"({player.name} rolled d{dice_sides} for {label}: {v})", is_party=True)
        else:
            v = player_or_gm_roll(gs, dice_sides, label=label)
        rolls.append(v)

    base_roll = sum(rolls)
    # Build roll description
    if dice_count == 1:
        roll_desc = str(base_roll)
    else:
        roll_desc = '+'.join(str(x) for x in rolls) + f" = {base_roll}"

    # Calculate ability score bonus for damage (each skill level = +1 damage)
    ability_bonus = 0
    
    # Determine which ability score to use for damage based on class and attack
    if attack_str:
        attack_lower = attack_str.lower()
        
        # Use the same logic as get_spell_stat_display to determine the correct ability
        # Healing spells use Wisdom for most classes
        if any(word in attack_lower for word in ['heal', 'blessing', 'mercy', 'soothing', 'cure', 'restoration', 'regeneration']):
            ability_bonus = max(0, player.wisdom)
        # Class-specific attack ability determination
        elif player.cls == 'Wizard':
            ability_bonus = max(0, player.intelligence)
        elif player.cls == 'Sorcerer':
            ability_bonus = max(0, player.charisma)
        elif player.cls == 'Warlock':
            ability_bonus = max(0, player.charisma)
        elif player.cls == 'Cleric':
            ability_bonus = max(0, player.wisdom)
        elif player.cls == 'Druid':
            ability_bonus = max(0, player.wisdom)
        elif player.cls == 'Paladin':
            ability_bonus = max(0, player.charisma)
        elif player.cls == 'Ranger':
            ability_bonus = max(0, player.wisdom)
        elif player.cls == 'Bard':
            ability_bonus = max(0, player.charisma)
        elif player.cls == 'Artificer':
            ability_bonus = max(0, player.intelligence)
        # For non-spell attacks (physical abilities), check attack type
        elif any(word in attack_lower for word in ['magic', 'spell', 'arcane', 'divine', 'eldritch', 'mystic', 'elemental', 'fire', 'ice', 'lightning', 'frost', 'flame', 'bolt', 'ray', 'blast']):
            # Magical attack - use class spellcasting stat
            if player.cls == 'Wizard':
                ability_bonus = max(0, player.intelligence)
            elif player.cls in ['Sorcerer', 'Warlock', 'Bard', 'Paladin']:
                ability_bonus = max(0, player.charisma)
            elif player.cls in ['Cleric', 'Druid', 'Ranger']:
                ability_bonus = max(0, player.wisdom)
            else:
                ability_bonus = max(0, player.intelligence)  # Default magical attacks to Intelligence
        # Physical abilities use Str or Dex
        elif any(word in attack_lower for word in ['strike', 'swing', 'slam', 'smash', 'charge', 'crush', 'throw', 'grapple']):
            ability_bonus = max(0, player.strength)
        elif any(word in attack_lower for word in ['shot', 'dart', 'arrow', 'bolt', 'pierce', 'stab', 'flicker']):
            ability_bonus = max(0, player.dexterity)
        # Default based on class for other abilities
        elif player.cls in ['Fighter', 'Barbarian', 'Paladin']:
            ability_bonus = max(0, player.strength)
        elif player.cls in ['Rogue', 'Ranger', 'Monk']:
            ability_bonus = max(0, player.dexterity)
        elif player.cls == 'Wizard':
            ability_bonus = max(0, player.intelligence)
        elif player.cls in ['Sorcerer', 'Warlock', 'Bard']:
            ability_bonus = max(0, player.charisma)
        elif player.cls in ['Cleric', 'Druid']:
            ability_bonus = max(0, player.wisdom)
        else:
            # Fallback to weapon-based skills if no class match
            if player.weapon in STRENGTH_WEAPONS:
                ability_bonus = max(0, player.strength)
            elif player.weapon in DEXTERITY_WEAPONS:
                ability_bonus = max(0, player.dexterity)
    else:
        # Default weapon-based attacks
        if player.weapon in STRENGTH_WEAPONS:
            ability_bonus = max(0, player.strength)
        elif player.weapon in DEXTERITY_WEAPONS:
            ability_bonus = max(0, player.dexterity)
    
    level_bonus = (player.level // 2)
    dmg = base_roll + weapon_flat + ability_bonus + level_bonus
    
    # Debug information to help identify which skill is being used
    skill_used = "None"
    if attack_str:
        attack_lower = attack_str.lower()
        
        # Determine skill used based on same logic as ability bonus calculation
        if any(word in attack_lower for word in ['heal', 'blessing', 'mercy', 'soothing', 'cure', 'restoration', 'regeneration']):
            skill_used = f"Wisdom({player.wisdom})"
        elif player.cls == 'Wizard':
            skill_used = f"Intelligence({player.intelligence})"
        elif player.cls == 'Sorcerer':
            skill_used = f"Charisma({player.charisma})"
        elif player.cls == 'Warlock':
            skill_used = f"Charisma({player.charisma})"
        elif player.cls == 'Cleric':
            skill_used = f"Wisdom({player.wisdom})"
        elif player.cls == 'Druid':
            skill_used = f"Wisdom({player.wisdom})"
        elif player.cls == 'Paladin':
            skill_used = f"Charisma({player.charisma})"
        elif player.cls == 'Ranger':
            skill_used = f"Wisdom({player.wisdom})"
        elif player.cls == 'Bard':
            skill_used = f"Charisma({player.charisma})"
        elif player.cls == 'Artificer':
            skill_used = f"Intelligence({player.intelligence})"
        elif any(word in attack_lower for word in ['magic', 'spell', 'arcane', 'divine', 'eldritch', 'mystic', 'elemental', 'fire', 'ice', 'lightning', 'frost', 'flame', 'bolt', 'ray', 'blast']):
            if player.cls == 'Wizard':
                skill_used = f"Intelligence({player.intelligence})"
            elif player.cls in ['Sorcerer', 'Warlock', 'Bard', 'Paladin']:
                skill_used = f"Charisma({player.charisma})"
            elif player.cls in ['Cleric', 'Druid', 'Ranger']:
                skill_used = f"Wisdom({player.wisdom})"
            else:
                skill_used = f"Intelligence({player.intelligence})"
        elif any(word in attack_lower for word in ['strike', 'swing', 'slam', 'smash', 'charge', 'crush', 'throw', 'grapple']):
            skill_used = f"Strength({player.strength})"
        elif any(word in attack_lower for word in ['shot', 'dart', 'arrow', 'bolt', 'pierce', 'stab', 'flicker']):
            skill_used = f"Dexterity({player.dexterity})"
        elif player.cls in ['Fighter', 'Barbarian', 'Paladin']:
            skill_used = f"Strength({player.strength})"
        elif player.cls in ['Rogue', 'Ranger', 'Monk']:
            skill_used = f"Dexterity({player.dexterity})"
        elif player.cls == 'Wizard':
            skill_used = f"Intelligence({player.intelligence})"
        elif player.cls in ['Sorcerer', 'Warlock', 'Bard']:
            skill_used = f"Charisma({player.charisma})"
        elif player.cls in ['Cleric', 'Druid']:
            skill_used = f"Wisdom({player.wisdom})"
        else:
            if player.weapon in STRENGTH_WEAPONS:
                skill_used = f"Strength({player.strength})"
            elif player.weapon in DEXTERITY_WEAPONS:
                skill_used = f"Dexterity({player.dexterity})"
    else:
        if player.weapon in STRENGTH_WEAPONS:
            skill_used = f"Strength({player.strength})"
        elif player.weapon in DEXTERITY_WEAPONS:
            skill_used = f"Dexterity({player.dexterity})"
    
    print(f"DEBUG: Player level: {player.level}, Skill used: {skill_used}, Ability bonus: {ability_bonus}, Level bonus: {level_bonus}")
    
    desc = f"{dice_count}d{dice_sides} roll {roll_desc} + weapon_rarity({weapon_flat}) + ability_score({ability_bonus}) + lvl({level_bonus}) = {dmg}"
    if player.plus1_dmg_today:
        dmg += 1
        desc += "+1(drink)"

    # Special weapon effects for high-tier weapons
    w = player.gear.get('Weapon')
    if w:
        if w.rarity == 'Mythic':
            # Mythic weapons: +2 damage on every hit + special effect on nat 20
            mythic_bonus = 2
            dmg += mythic_bonus
            desc += f" + mythic_power({mythic_bonus})"
            
            if attack_roll == 20:
                # Super special move: Devastating Strike
                devastating_bonus = roll_dice(12) + player.level
                dmg += devastating_bonus
                desc += f" + DEVASTATING_STRIKE({devastating_bonus})"
                print(f"*** MYTHIC DEVASTATING STRIKE! Your {w.name} unleashes devastating power!")
                print(f"*** Bonus damage: {devastating_bonus} (1d12 + level)")
                
        elif w.rarity == 'Legendary':
            if attack_roll == 20:
                # Legendary special: Heroic Strike
                heroic_bonus = roll_dice(8) + (player.level // 2)
                dmg += heroic_bonus
                desc += f" + HEROIC_STRIKE({heroic_bonus})"
                print(f"** LEGENDARY HEROIC STRIKE! Your {w.name} shines with legendary power!")
                print(f"** Bonus damage: {heroic_bonus} (1d8 + level/2)")

    return dmg, desc


def enemy_loot_drop(enemy_name: str, gs: GameState, enemy_level: int = 1, player_wisdom: int = 10) -> Optional[Dict[str,str]]:
    """
    Enhanced loot system with scaling based on enemy level and player wisdom.
    Base chances: Common 60%, Uncommon 20%, Rare 15%, Epic 4%, Legendary 0.98%, Mythic 0.02%
    """
    # Calculate bonus from enemy level (0.5% better rarity per level)
    level_bonus = (enemy_level - 1) * 0.5
    # Calculate bonus from wisdom (0.2% better rarity per wisdom point)
    wisdom_bonus = player_wisdom * 0.2
    
    total_bonus = level_bonus + wisdom_bonus
    
    # Adjust base percentages
    base_common = 60.0
    base_uncommon = 20.0
    base_rare = 15.0
    base_epic = 4.0
    base_legendary = 0.98
    base_mythic = 0.02
    
    # Apply bonuses by reducing common and redistributing
    bonus_to_distribute = min(total_bonus, base_common - 5)  # Never reduce common below 5%
    
    # Distribute bonus proportionally to higher rarities
    mythic = base_mythic + (bonus_to_distribute * 0.02)
    legendary = base_legendary + (bonus_to_distribute * 0.15)
    epic = base_epic + (bonus_to_distribute * 0.25)
    rare = base_rare + (bonus_to_distribute * 0.33)
    uncommon = base_uncommon + (bonus_to_distribute * 0.25)
    common = base_common - bonus_to_distribute
    
    # Roll for rarity
    r = random.random() * 100
    
    if r <= common:
        rarity = 'Common'
        pool = ENEMY_MATS['Common']
    elif r <= common + uncommon:
        rarity = 'Uncommon'
        pool = ENEMY_MATS['Uncommon']
    elif r <= common + uncommon + rare:
        rarity = 'Rare'
        pool = ENEMY_MATS['Rare']
    elif r <= common + uncommon + rare + epic:
        rarity = 'Epic'
        pool = ENEMY_MATS['Epic']
    elif r <= common + uncommon + rare + epic + legendary:
        rarity = 'Legendary'
        pool = ENEMY_MATS['Legendary']
    else:
        rarity = 'Mythic'
        pool = ENEMY_MATS['Mythic']
    
    name = random.choice(pool)
    
    # Mythic items drop as "Unidentified" and need wizard identification
    if rarity == 'Mythic':
        name = f"Unidentified {name}"
    
    return {'name': name, 'rarity': rarity}


def chest_gear_drop(gs: GameState, enemy_level: int = 1, player_wisdom: int = 10) -> Optional[Dict[str,str]]:
    """
    Chest loot system that only drops gear (weapons, armor, jewelry), not crafting materials.
    Uses same rarity chances as enemy_loot_drop but selects only from equippable items.
    """
    # Calculate bonus from enemy level (0.5% better rarity per level)
    level_bonus = (enemy_level - 1) * 0.5
    # Calculate bonus from wisdom (0.2% better rarity per wisdom point)
    wisdom_bonus = player_wisdom * 0.2
    
    total_bonus = level_bonus + wisdom_bonus
    
    # Adjust base percentages (same as enemy_loot_drop)
    base_common = 60.0
    base_uncommon = 20.0
    base_rare = 15.0
    base_epic = 4.0
    base_legendary = 0.98
    base_mythic = 0.02
    
    # Apply bonuses by reducing common and redistributing
    bonus_to_distribute = min(total_bonus, base_common - 5)  # Never reduce common below 5%
    
    # Distribute bonus proportionally to higher rarities
    mythic = base_mythic + (bonus_to_distribute * 0.02)
    legendary = base_legendary + (bonus_to_distribute * 0.15)
    epic = base_epic + (bonus_to_distribute * 0.25)
    rare = base_rare + (bonus_to_distribute * 0.33)
    uncommon = base_uncommon + (bonus_to_distribute * 0.25)
    common = base_common - bonus_to_distribute
    
    # Roll for rarity
    r = random.random() * 100
    
    if r <= common:
        rarity = 'Common'
    elif r <= common + uncommon:
        rarity = 'Uncommon'
    elif r <= common + uncommon + rare:
        rarity = 'Rare'
    elif r <= common + uncommon + rare + epic:
        rarity = 'Epic'
    elif r <= common + uncommon + rare + epic + legendary:
        rarity = 'Legendary'
    else:
        rarity = 'Mythic'
    
    # Select gear type (weapon, armor, or jewelry)
    gear_types = ['weapon', 'armor', 'jewelry']
    gear_type = random.choice(gear_types)
    
    if gear_type == 'weapon':
        if rarity == 'Mythic':
            # Mythic weapons from WEAPON_BASE_DICE
            mythic_weapons = [name for name in WEAPON_BASE_DICE.keys() 
                             if name in ["Worldrender Blade", "Voidcaller Staff", "Genesis Hammer", 
                                        "Starfall Bow", "Omnislayer Dagger", "Realitys Edge", 
                                        "Divine Executioner", "Cosmic Ripper", "Eternity Cleaver", "Chaos Incarnate"]]
            if mythic_weapons:
                name = random.choice(mythic_weapons)
            else:
                name = random.choice(MELEE_WEAPONS + RANGED_WEAPONS)
        else:
            # Regular weapons
            name = random.choice(MELEE_WEAPONS + RANGED_WEAPONS)
    elif gear_type == 'armor':
        if rarity in ARMOR_ITEMS:
            armor_list = ARMOR_ITEMS[rarity]
            armor_item = random.choice(armor_list)
            name = armor_item['name']
        else:
            # Fallback to common armor
            armor_item = random.choice(ARMOR_ITEMS['Common'])
            name = armor_item['name']
    else:  # jewelry
        if rarity in JEWELRY_ITEMS:
            jewelry_types = ['necklaces', 'rings']
            jewelry_type = random.choice(jewelry_types)
            if jewelry_type in JEWELRY_ITEMS[rarity]:
                jewelry_list = JEWELRY_ITEMS[rarity][jewelry_type]
                name = random.choice(jewelry_list)
            else:
                # Fallback to common jewelry
                name = random.choice(JEWELRY_ITEMS['Common']['necklaces'] + JEWELRY_ITEMS['Common']['rings'])
        else:
            # Fallback to common jewelry
            name = random.choice(JEWELRY_ITEMS['Common']['necklaces'] + JEWELRY_ITEMS['Common']['rings'])
    
    # Mythic items drop as "Unidentified" and need wizard identification
    if rarity == 'Mythic':
        name = f"Unidentified {name}"
    
    return {'name': name, 'rarity': rarity}


def npc_ai_select_enemy_target(enemies: List[dict]) -> dict:
    """AI selects enemy target. Prefers lowest HP enemy to finish them off."""
    alive = [e for e in enemies if e['hp'] > 0]
    if not alive:
        return None
    
    # Strategy: Target enemy with lowest HP to finish them quickly
    # But with 20% chance, attack random enemy for variety
    if random.random() < 0.2:
        return random.choice(alive)
    else:
        return min(alive, key=lambda e: e['hp'])

def npc_ai_select_ally_target(party: List[Character]) -> Character:
    """AI selects ally to heal. Prefers most injured ally."""
    alive_allies = [p for p in party if p.hp > 0]
    if not alive_allies:
        return None
    
    # Heal the ally with lowest HP percentage
    return min(alive_allies, key=lambda p: p.hp / p.max_hp if p.max_hp > 0 else 1)

def npc_ai_decision(npc: Character, enemies: List[dict]) -> str:
    """AI logic for NPC decisions in combat. Returns choice as string."""
    # Advanced AI strategy:
    # - Use health potion if HP is below 25% and has one
    # - Choose attacks based on situation and enemy count
    
    health_percentage = npc.hp / npc.max_hp if npc.max_hp > 0 else 0
    alive_enemies = len([e for e in enemies if e['hp'] > 0])
    num_attacks = len(npc.attacks) if npc.attacks else 2  # Default to 2 if no attacks learned
    
    # Calculate option numbers dynamically
    potion_option = str(num_attacks + 1)
    retreat_option = str(num_attacks + 2)
    
    # Critical health - use potion if available
    if health_percentage < 0.25 and npc.inventory.get('Small Health Potion', {}).get('qty', 0) > 0:
        return potion_option
    
    # Smart attack selection based on situation
    if num_attacks > 0:
        if alive_enemies > 2:
            # Multiple enemies - prefer earlier attacks (more reliable)
            return '1' if random.random() < 0.8 else str(min(2, num_attacks))
        elif alive_enemies == 1:
            # Single enemy - can risk using varied attacks
            attack_choice = random.randint(1, min(3, num_attacks))  # Use up to 3rd attack
            return str(attack_choice)
        else:
            # Default to first attack
            return '1'
    else:
        # No learned attacks, use defaults
        return '1' if random.random() < 0.7 else '2'

def use_racial_ability(player: Character, gs: GameState, party: List[Character], enemies: List[dict]) -> bool:
    """Execute racial ability. Returns True if successful, False if failed/cancelled."""
    race = player.race
    racial_bonus = RACIAL_BONUSES.get(race, {})
    ability_desc = racial_bonus.get("ability", "")
    
    print(f"Using {race} racial ability: {ability_desc}")
    
    # Implementation based on ability description
    if "Heal self or ally 1d6 HP after a kill" in ability_desc:  # Aasimar
        # Check if any enemy was killed this turn (simplified - just heal)
        heal_amt = roll_dice(6)
        allies = [p for p in party if p.hp > 0]
        if len(allies) == 1:
            target = allies[0]
        else:
            print("Choose ally to heal:")
            for i, ally in enumerate(allies, 1):
                print(f"{i}) {ally.name} — HP {ally.hp}/{ally.max_hp}")
            choice = ask("Choose ally number: ").strip()
            if not choice.isdigit() or int(choice) < 1 or int(choice) > len(allies):
                print("Invalid choice.")
                return False
            target = allies[int(choice) - 1]
        target.heal(heal_amt)
        print(f"Radiant Strike heals {target.name} for {heal_amt} HP!")
        return True
        
    elif "Deal 1d6 damage to all enemies" in ability_desc:  # Dragonborn
        damage = roll_dice(6)
        alive_enemies = [e for e in enemies if e['hp'] > 0]
        for enemy in alive_enemies:
            enemy['hp'] -= damage
            print(f"Draconic Breath deals {damage} damage to {enemy['name']}!")
            if enemy['hp'] <= 0:
                print(f"{enemy['name']} defeated by dragon breath!")
        return True
        
    elif "Reduce incoming damage by 1d6" in ability_desc:  # Dwarf - Stone's Endurance
        reduction = roll_dice(6)
        print(f"Stone's Endurance activated! Next damage reduced by {reduction}.")
        # This would need to be implemented in damage calculation
        return True
        
    elif "Add +2 to an attack roll" in ability_desc:  # Elf - Precision Shot
        print("Precision Shot activated! Your next attack gets +2 to hit!")
        # This would need to be implemented in attack rolls
        return True
        
    elif "Force enemy attack –2" in ability_desc:  # Gnome - Nimble Reflex
        print("Nimble Reflex activated! Enemy attacks get -2 penalty this turn!")
        return True
        
    elif "+2 melee damage" in ability_desc:  # Various races
        print(f"{ability_desc.split(':')[0]} activated! Your next melee attack deals +2 damage!")
        return True
        
    elif "Bonus attack at half damage" in ability_desc:  # Halfling - Quick Jab
        alive_enemies = [e for e in enemies if e['hp'] > 0]
        if not alive_enemies:
            print("No enemies to attack!")
            return False
        print("Choose target for Quick Jab:")
        for i, enemy in enumerate(alive_enemies, 1):
            print(f"{i}) {enemy['name']} — HP {enemy['hp']}/{enemy['max_hp']}")
        choice = ask("Choose target number: ").strip()
        if not choice.isdigit() or int(choice) < 1 or int(choice) > len(alive_enemies):
            print("Invalid choice.")
            return False
        target = alive_enemies[int(choice) - 1]
        
        # Half damage attack
        damage, _ = compute_player_damage(player, gs, 0)
        damage = damage // 2
        target['hp'] -= damage
        print(f"Quick Jab deals {damage} damage to {target['name']}!")
        if target['hp'] <= 0:
            print(f"{target['name']} defeated!")
        return True
        
    elif "You + ally gain +1 to hit until next turn" in ability_desc:  # Half-Elf
        print("Battle Harmony activated! You and one ally gain +1 to hit!")
        return True
        
    elif "Drop to 1 HP instead of 0 & double damage for 1 turn" in ability_desc:  # Half-Orc
        print("Rageborn activated! You resist death and gain double damage!")
        player.set_hp(max(1, player.hp))
        return True
        
    elif "+1 to any attack or damage roll" in ability_desc:  # Human
        print("Adaptable Fighter activated! Your next attack or damage gets +1!")
        return True
        
    else:
        # Generic +damage abilities
        if "+1d4" in ability_desc or "+2 damage" in ability_desc or "+3 damage" in ability_desc:
            print(f"{ability_desc.split(':')[0]} activated! Enhanced attack incoming!")
            return True
        else:
            print("Racial ability activated!")
            return True

def start_combat(gs: GameState, players: List[Character], enemies: List[dict]) -> str:
    # Turn-based: players act first, then enemies. Return 'victory' or 'defeat' or 'retreat'
    party = players[:]
    print('\n' + '='*80)
    print('⚔️  COMBAT INITIATED  ⚔️'.center(80))
    print('='*80)
    print('🎯 Prepare for battle!')
    print('📊 Use {Stats} or !background during combat for information')
    print('='*80)
    
    # Show battle stats in GUI if available
    global gui_instance
    if gui_instance:
        gui_instance.show_battle_stats()
        # Initialize battle stats display
        gui_instance.update_battle_stats(party, enemies, target_enemy=None)
    
    # Show enemy stats
    def show_status():
        print('\n' + '='*80)
        print('🛡️  BATTLE STATUS  ⚔️'.center(80))
        print('='*80)
        
        # Party Status
        print('\n🔵 PARTY MEMBERS:')
        print('-'*60)
        for p in party:
            gold_amt = p.inventory.get("Gold", {"qty":0})["qty"]
            
            # Health status with visual bar
            hp_percent = p.hp / p.max_hp if p.max_hp > 0 else 0
            bar_length = 20
            filled = int(bar_length * hp_percent)
            health_bar = '█' * filled + '░' * (bar_length - filled)
            
            # Health status color/emoji
            if p.hp <= 0:
                health_status = "💀 DEFEATED"
            elif hp_percent < 0.3:
                health_status = "🔴 CRITICAL"
            elif hp_percent < 0.6:
                health_status = "🟡 WOUNDED"
            else:
                health_status = "🟢 HEALTHY"
            
            print(f"\n📋 {p.name} (Level {p.level})")
            print(f"   💚 Health: {p.hp:>3}/{p.max_hp:<3} [{health_bar}] {health_status}")
            print(f"   🛡️  Armor:  {p.armor:>3}     ⚡ XP: {p.xp:>4}/{p.xp_to_next:<4}     💰 Gold: {gold_amt:>4}g")
            
            # Show available attacks
            print(f"   ⚔️  Attacks:")
            if p.attacks:
                for ai, atk in enumerate(p.attacks, start=1):
                    print(f"      {ai}) {atk}")
            else:
                print(f"      (No attacks available)")
        
        # Enemy Status
        print('\n🔴 ENEMIES:')
        print('-'*60)
        for i,e in enumerate(enemies, start=1):
            lvl = e.get('level', 1)
            dmg_str = e.get('dmg', enemy_damage_for(e['name'], lvl))
            
            # Health status with visual bar
            if e['hp'] <= 0:
                health_status = "💀 DEFEATED"
                health_bar = '░' * 20
                hp_display = f"0/{e['max_hp']}"
            else:
                hp_percent = e['hp'] / e['max_hp'] if e['max_hp'] > 0 else 0
                bar_length = 20
                filled = int(bar_length * hp_percent)
                health_bar = '█' * filled + '░' * (bar_length - filled)
                hp_display = f"{e['hp']}/{e['max_hp']}"
                
                if hp_percent < 0.3:
                    health_status = "🔴 CRITICAL"
                elif hp_percent < 0.6:
                    health_status = "🟡 WOUNDED"
                else:
                    health_status = "🟢 HEALTHY"
            
            print(f"\n👹 {i}. {e['name']} (Level {lvl})")
            print(f"   💚 Health: {hp_display:>7} [{health_bar}] {health_status}")
            print(f"   ⚔️  Damage: {dmg_str}")
        
        print('\n' + '='*80)

    while True:
        # Check if all enemies dead
        alive_enemies = [e for e in enemies if e['hp'] > 0]
        if not alive_enemies:
            print('\n' + '='*80)
            print('🎉  VICTORY!  🎉'.center(80))
            print('='*80)
            print('🏆 All enemies have been defeated!')
            print('💫 The battle is won!')
            print('='*80)
            # Reset racial abilities for next battle
            for p in party:
                p.racial_used = False
            # Hide battle stats in GUI
            if gui_instance:
                gui_instance.hide_battle_stats()
            return 'victory'
        # Check if party down
        if all(p.hp <= 0 for p in party):
            print('\n' + '='*80)
            print('💀  DEFEAT  💀'.center(80))
            print('='*80)
            print('⚰️  All party members have fallen.')
            print('🌫️  The battle is lost...')
            print('='*80)
            # Reset racial abilities for next battle
            for p in party:
                p.racial_used = False
            # Hide battle stats in GUI
            if gui_instance:
                gui_instance.hide_battle_stats()
            return 'defeat'

        # Player turns (iterate through party)
        for p in party:
            if p.hp <= 0:
                continue
            show_status()
            # Update battle stats in GUI (clear any target highlighting)
            if gui_instance:
                gui_instance.update_battle_stats(party, enemies, target_enemy=None)
            print(f"\n{p.name}'s turn.")
            
            # Calculate option numbers based on available attacks (same for both NPC and human)
            attack_options = []
            for i, attack in enumerate(p.attacks):
                attack_options.append(str(i + 1))
            
            # If no attacks, use default options
            if not p.attacks:
                attack_options = ['1', '2']
            
            # Calculate next option numbers after attacks
            next_option = len(attack_options) + 1
            item_option = str(next_option)
            racial_option = str(next_option + 1)
            retreat_option = str(next_option + 2)
            stats_option = str(next_option + 3)
            
            if p.is_npc:
                # NPC AI decision
                choice = npc_ai_decision(p, [e for e in enemies if e['hp'] > 0])
                # Build action names dynamically based on available attacks
                action_names = {}
                for i, attack in enumerate(p.attacks):
                    action_names[str(i + 1)] = attack
                if not p.attacks:
                    action_names['1'] = 'Basic Strike'
                    action_names['2'] = 'Heavy Strike'
                
                action_names[item_option] = 'Use Health Potion'
                action_names[retreat_option] = 'Retreat'
                
                print(f"{p.name} (NPC) chooses: {action_names.get(choice, 'Attack')}")
            else:
                # Human player input
                print("Choose an action:")
                # Display all available attacks
                for i, attack in enumerate(p.attacks):
                    stat_display = get_spell_stat_display(attack, p.cls)
                    print(f'{i + 1}) {attack} {stat_display}')
                
                # If no attacks, show defaults
                if not p.attacks:
                    print('1) Basic Strike')
                    print('2) Heavy Strike')
                
                print(f'{item_option}) Use Item (Small Health Potion)')
                
                # Show racial ability option if available
                racial_bonus = RACIAL_BONUSES.get(p.race, {})
                racial_ability = racial_bonus.get("ability", "No special ability")
                if not p.racial_used:
                    print(f'{racial_option}) Racial Ability — {racial_ability} [AVAILABLE]')
                else:
                    print(f'{racial_option}) Racial Ability — {racial_ability} [USED]')
                
                print(f'{retreat_option}) Retreat to town')
                print(f'{stats_option}) {{Stats}}')
                
                valid_choices = attack_options + [item_option, racial_option, retreat_option, stats_option, '{Stats}']
                choice = ask(f'Choose 1-{stats_option}: ').strip()
                while choice not in valid_choices:
                    choice = ask(f'Invalid choice. Choose 1-{stats_option}: ').strip()
                if choice == stats_option or choice == '{Stats}':
                    show_stats(gs)
                    # re-ask
                    valid_choices_no_stats = attack_options + [item_option, racial_option, retreat_option]
                    choice = ask(f'Choose 1-{retreat_option}: ').strip()
                    while choice not in valid_choices_no_stats:
                        choice = ask(f'Invalid choice. Choose 1-{retreat_option}: ').strip()

            # Check if an attack was selected
            attack_selected = False
            attack_index = -1
            if choice.isdigit():
                choice_num = int(choice)
                if 1 <= choice_num <= len(p.attacks):
                    attack_selected = True
                    attack_index = choice_num - 1
                elif not p.attacks and choice_num in [1, 2]:
                    # Handle default attacks when player has no learned attacks
                    attack_selected = True
                    attack_index = choice_num - 1
            
            if attack_selected:
                # Attack selected (could be a damaging attack or a healing attack)
                attack_str = None
                if p.attacks and 0 <= attack_index < len(p.attacks):
                    attack_str = p.attacks[attack_index]
                elif not p.attacks:
                    # Default attacks for players with no learned moves
                    attack_str = 'Basic Strike' if attack_index == 0 else 'Heavy Strike'

                is_heal = False
                if attack_str and 'heal' in attack_str.lower():
                    is_heal = True

                if is_heal:
                    # Healing attacks target allies (including self). Roll the attack's dice as the heal amount
                    allies = [pp for pp in party if pp.hp > 0]
                    
                    if p.is_npc:
                        # NPC AI selects heal target
                        target_player = npc_ai_select_ally_target(allies)
                        if target_player:
                            print(f"{p.name} (NPC) chooses to heal {target_player.name}")
                        else:
                            print('No valid heal target; action wasted.')
                            continue
                    else:
                        # Human player selects heal target
                        for i,pp in enumerate(allies, start=1):
                            print(f"{i}) {pp.name} — HP {pp.hp}/{pp.max_hp}")
                        ti = ask('Choose ally to heal (number): ').strip()
                        if not ti.isdigit() or int(ti) < 1 or int(ti) > len(allies):
                            print('Invalid target; action wasted.')
                            continue
                        else:
                            target_player = allies[int(ti)-1]
                    
                    heal_amt, desc = compute_player_damage(p, gs, attack_index)
                    # apply heal and show description
                    target_player.heal(heal_amt)
                    print(f"{p.name} uses {attack_str or 'a heal'} on {target_player.name}: healed {heal_amt} HP. ({desc})")
                else:
                    # Damaging attack: choose target from alive enemies and perform hit roll
                    alive = [e for e in enemies if e['hp']>0]
                    
                    if p.is_npc:
                        # NPC AI selects attack target
                        target = npc_ai_select_enemy_target(enemies)
                        if target:
                            # Update GUI to highlight the selected target
                            if gui_instance:
                                gui_instance.update_battle_stats(party, enemies, target)
                            print_combat_message(f"{p.name} (NPC) attacks {target['name']}", is_party=True, add_pause=True)
                            # NPC performs complete attack sequence
                            enemy_level = target.get('level', target.get('max_hp', 1)//5)
                            player_level = p.level
                            # Hit thresholds: enemy lower level -> need 6+, same level -> need 7+, higher level -> need 8+
                            if enemy_level < player_level:
                                needed = 6
                            elif enemy_level == player_level:
                                needed = 7
                            else:
                                needed = 8
                            # NPC rolls automatically
                            roll = roll_dice(20)
                            print_combat_message(f"{p.name} rolled d20: {roll} (need {needed}+)", is_party=True)
                            if roll == 20:
                                dmg,desc = compute_player_damage(p, gs, attack_index, roll)
                                dmg *= 2
                                print_combat_message(f"Critical! {desc}; damage doubled to {dmg}", is_party=True)
                                target['hp'] -= dmg
                            elif roll < needed:
                                print_combat_message('Attack missed!', is_party=True)
                            else:
                                dmg,desc = compute_player_damage(p, gs, attack_index, roll)
                                print_combat_message(f"Hit! {desc}; damage {dmg}", is_party=True)
                                target['hp'] -= dmg
                            if target['hp'] <= 0:
                                print_combat_message(f"{target['name']} defeated!", is_party=True)
                                # Gold drop for final hit (5-10 gold)
                                gold_drop = random.randint(5, 10)
                                ensure_item(p.inventory, 'Gold', 'Common', gold_drop)
                                print_combat_message(f"{p.name} gained {gold_drop} gold from the final hit!", is_party=True)
                                
                                # 10% chance for enemy to drop gear on kill
                                if random.random() < 0.10:  # 10% chance
                                    surviving_players = [pl for pl in party if pl.hp > 0]
                                    max_wisdom = max(pl.wisdom for pl in surviving_players) if surviving_players else 10
                                    enemy_level = target.get('level', 1)
                                    drop = enemy_loot_drop(target['name'], gs, enemy_level, max_wisdom)
                                    if drop:
                                        add_equipment_drop(p, drop['name'], drop['rarity'], 1, level=1)
                                        print_combat_message(f"{p.name} found: {format_item(drop['name'], drop['rarity'])} from {target['name']}", is_party=True)
                        else:
                            print('No valid targets; action wasted.')
                            continue
                    else:
                        # Human player selects attack target
                        for i,e in enumerate(alive, start=1):
                            status = 'defeated' if e['hp'] <= 0 else f"HP {e['hp']}/{e['max_hp']}"
                            print(f"{i}) {e['name']} — {status}")
                        ti = ask('Choose target number: ').strip()
                        if not ti.isdigit() or int(ti)<1 or int(ti)>len(alive):
                            print('Invalid target; action wasted.')
                            continue
                        else:
                            target = alive[int(ti)-1]
                        
                        # Update GUI to highlight the selected target
                        if gui_instance:
                            gui_instance.update_battle_stats(party, enemies, target)
                        
                        # Dynamic hit roll: chance depends on player level, enemy level, and player's Offense talent
                        enemy_level = target.get('level', target.get('max_hp', 1)//5)
                        player_level = p.level
                        # Hit thresholds per user request:
                        # enemy lower level -> need 6+, same level -> need 7+, higher level -> need 8+
                        if enemy_level < player_level:
                            needed = 6
                        elif enemy_level == player_level:
                            needed = 7
                        else:
                            needed = 8
                        roll = player_or_gm_roll(gs, 20, label=f'attack (need {needed}+)')
                        print_combat_message(f"You rolled d20: {roll} (need {needed}+)", is_party=True)
                        if roll == 20:
                            dmg,desc = compute_player_damage(p, gs, attack_index, roll)
                            dmg *= 2
                            print_combat_message(f"Critical! {desc}; damage doubled to {dmg}", is_party=True)
                            target['hp'] -= dmg
                        elif roll < needed:
                            print_combat_message('Attack missed!', is_party=True)
                        else:
                            dmg,desc = compute_player_damage(p, gs, attack_index, roll)
                            print_combat_message(f"Hit! {desc}; damage {dmg}", is_party=True)
                            target['hp'] -= dmg
                        if target['hp'] <= 0:
                            print_combat_message(f"{target['name']} defeated!", is_party=True)
                            # Gold drop for final hit (5-10 gold)
                            gold_drop = random.randint(5, 10)
                            ensure_item(p.inventory, 'Gold', 'Common', gold_drop)
                            print_combat_message(f"{p.name} gained {gold_drop} gold from the final hit!", is_party=True)
                            
                            # 10% chance for enemy to drop gear on kill
                            if random.random() < 0.10:  # 10% chance
                                surviving_players = [pl for pl in party if pl.hp > 0]
                                max_wisdom = max(pl.wisdom for pl in surviving_players) if surviving_players else 10
                                enemy_level = target.get('level', 1)
                                drop = enemy_loot_drop(target['name'], gs, enemy_level, max_wisdom)
                                if drop:
                                    add_equipment_drop(p, drop['name'], drop['rarity'], 1, level=1)
                                    print_combat_message(f"{p.name} found: {format_item(drop['name'], drop['rarity'])} from {target['name']}", is_party=True)

            elif choice == item_option:
                # Use small health potion if present
                if p.spend_item('Small Health Potion',1):
                    heal_amt = 8 + (p.level//2)
                    p.heal(heal_amt)
                    print(f"Used Small Health Potion. Healed {heal_amt} HP.")
                else:
                    print('No Small Health Potion available.')
            elif choice == racial_option and not p.is_npc:
                # Racial Ability (only for human players)
                if p.racial_used:
                    print("Your racial ability has already been used this battle.")
                    continue
                
                racial_bonus = RACIAL_BONUSES.get(p.race, {})
                if not racial_bonus:
                    print("No racial ability available.")
                    continue
                
                # Use racial ability
                p.racial_used = True
                success = use_racial_ability(p, gs, party, enemies)
                if not success:
                    continue  # Action failed, try again
                    
            elif choice == retreat_option:
                # Retreat
                print("Are you sure you want to retreat?")
                print("1) Yes")
                print("2) No")
                confirm = ask("Choose 1 or 2: ")
                if confirm == '1':
                    # Reset racial abilities for next battle
                    for p in party:
                        p.racial_used = False
                    # Hide battle stats in GUI
                    if gui_instance:
                        gui_instance.hide_battle_stats()
                    return 'retreat'
                else:
                    continue
            # after player's action, check if enemies remain
        # Enemies' turn
        for e in [en for en in enemies if en['hp']>0]:
            # pick random alive player
            alive_players = [pp for pp in party if pp.hp>0]
            if not alive_players:
                break
            target = random.choice(alive_players)
            # Enemy attack announcement with pause
            print_combat_message(f"{e['name']} attacks {target.name}!", is_party=False, add_pause=True)
            # Enemy attack roll
            eroll = roll_dice(20)
            print_combat_message(f"{e['name']} rolls d20: {eroll}", is_party=False)
            # parse enemy damage die like '1d6'
            m = re.search(r"(\d+)d(\d+)", e.get('dmg', '1d6'))
            if m:
                cnt = int(m.group(1))
                sides = int(m.group(2))
            else:
                cnt = 1
                sides = 6
            def roll_enemy_damage(critical=False):
                total = 0
                roll_details = []
                for _ in range(cnt):
                    r = roll_dice(sides)
                    roll_details.append(str(r))
                    total += r
                if cnt > 1:
                    print_combat_message(f"{e['name']} rolled {cnt}d{sides}: {'+'.join(roll_details)} = {total}", is_party=False)
                if critical:
                    total *= 2
                return total

            if eroll == 20:
                dmg = roll_enemy_damage(critical=True)
                print_combat_message(f"{e['name']} critical strike for {dmg} damage!", is_party=False)
                target.take_damage(dmg)
            elif eroll < 10:
                print_combat_message(f"{e['name']}'s attack missed {target.name}.", is_party=False)
            else:
                dmg = roll_enemy_damage()
                print_combat_message(f"{e['name']} hits {target.name} for {dmg} damage.", is_party=False)
                target.take_damage(dmg)

        # Update battle stats after enemy turn (clear any target highlighting)
        if gui_instance:
            gui_instance.update_battle_stats(party, enemies, target_enemy=None)
        
        # loop back to players

def fishing(gs: GameState):
    # Player selection for fishing
    human_players = [p for p in gs.players if not p.is_npc]
    if len(human_players) > 1:
        print("\nWho wants to go fishing?")
        for i, player in enumerate(human_players, 1):
            status = "✓ Available" if not player.daily_done.get("Fishing") else "✗ Already fished today"
            print(f"{i}) {player.name} - {status}")
        choice = choice_1to5(f"Choose 1-{len(human_players)}: ")
        try:
            p = human_players[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return
    else:
        p = human_players[0] if human_players else gs.players[0]
    
    if p.daily_done.get("Fishing"):
        print(f"{p.name} has already fished today.")
        return
    # Two independent catches
    catches = []
    for _ in range(2):
        rarity = _roll_for_rarity()
        choice = random.choice(FISH_POOL[rarity])
        ensure_item(p.inventory, choice, rarity, 1)
        catches.append((choice, rarity))
    p.daily_done["Fishing"] = True
    # All players get XP from fishing
    for player in gs.players:
        award_xp(player, gs, 10)
    names = ', '.join(f"{format_item(c, r)}" for c, r in catches)
    print(f"You fished up: {names} (+10 XP for each party member)")
    print("Fishing completed!")

def gathering(gs: GameState):
    # Player selection for gathering
    human_players = [p for p in gs.players if not p.is_npc]
    if len(human_players) > 1:
        print("\nWho wants to go gathering?")
        for i, player in enumerate(human_players, 1):
            status = "✓ Available" if not player.daily_done.get("Gathering") else "✗ Already gathered today"
            print(f"{i}) {player.name} - {status}")
        choice = choice_1to5(f"Choose 1-{len(human_players)}: ")
        try:
            p = human_players[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return
    else:
        p = human_players[0] if human_players else gs.players[0]
        
    if p.daily_done.get("Gathering"):
        print(f"{p.name} has already gathered today.")
        return
    finds = []
    for _ in range(2):
        rarity = _roll_for_rarity()
        choice = random.choice(GATHER_POOL[rarity])
        ensure_item(p.inventory, choice, rarity, 1)
        finds.append((choice, rarity))
    p.daily_done["Gathering"] = True
    # All players get XP from gathering
    for player in gs.players:
        award_xp(player, gs, 10)
    names = ', '.join(f"{format_item(c, r)}" for c, r in finds)
    print(f"You gathered: {names} (+10 XP for each party member)")
    print("Gathering completed!")

def hunting(gs: GameState):
    # Player selection for hunting
    human_players = [p for p in gs.players if not p.is_npc]
    if len(human_players) > 1:
        print("\nWho wants to go hunting?")
        for i, player in enumerate(human_players, 1):
            status = "✓ Available" if not player.daily_done.get("Hunting") else "✗ Already hunted today"
            print(f"{i}) {player.name} - {status}")
        choice = choice_1to5(f"Choose 1-{len(human_players)}: ")
        try:
            p = human_players[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return
    else:
        p = human_players[0] if human_players else gs.players[0]
        
    if p.daily_done.get("Hunting"):
        print(f"{p.name} has already hunted today.")
        return
    spoils = []
    for _ in range(2):
        rarity = _roll_for_rarity()
        choice = random.choice(HUNT_POOL[rarity])
        ensure_item(p.inventory, choice, rarity, 1)
        spoils.append((choice, rarity))
    p.daily_done["Hunting"] = True
    # All players get XP from hunting
    for player in gs.players:
        award_xp(player, gs, 10)
    names = ', '.join(f"{format_item(c, r)}" for c, r in spoils)
    print(f"You hunted and collected: {names} (+10 XP for each party member)")
    print("Hunting completed!")

def party_equipment_management(gs: GameState):
    """Allow any party member to equip/change their gear."""
    print("\n=== Equipment Management ===")
    print("Select party member to manage equipment:")
    
    for i, player in enumerate(gs.players, 1):
        print(f"{i}) {player.name} (Level {player.level} {player.cls})")
    print(f"{len(gs.players) + 1}) Back to town")
    
    try:
        choice = int(ask("Enter your choice: "))
        if choice == len(gs.players) + 1:
            return
        elif 1 <= choice <= len(gs.players):
            selected_player = gs.players[choice - 1]
            print(f"\nManaging equipment for {selected_player.name}")
            manage_player_equipment(gs, selected_player)
        else:
            print("Invalid choice.")
    except ValueError:
        print("Invalid input. Please enter a number.")

def rest_in_inn(gs: GameState):
    """Rest in the inn to go to the next day. This resets all daily activities, 
    regenerates market/blacksmith stock, and refills all players' health."""
    print("\n=== The Cozy Inn ===")
    print("The innkeeper offers you a warm bed for the night.")
    
    # Check if player has completed at least one quest/bounty/dungeon today
    if not gs.completed_quest_today:
        print("The innkeeper looks at you with concern.")
        print("'You haven't accomplished anything meaningful today, adventurer.'")
        print("'Complete at least one quest, bounty, or dungeon before you rest.'")
        print("'The town needs heroes who take action!'")
        return
    
    print("Resting will:")
    print("• Advance to the next day")
    print("• Reset fishing, gathering, and hunting")
    print("• Refresh the market and blacksmith with new items")
    print("• Fully restore all players' health")
    print("\n1) Rest for the night (5 gold)")
    print("2) Leave")
    
    choice = choice_1to5("Choose 1-2: ")
    
    if choice == '1':
        # Check if player has enough gold
        main_player = gs.players[0]
        if main_player.inventory.get('Gold', {}).get('qty', 0) < 5:
            print("You don't have enough gold to stay at the inn (5 gold required).")
            return
        
        # Deduct gold
        main_player.spend_item('Gold', 5)
        
        # Advance to next day
        gs.day += 1
        
        # Reset daily activities for all players
        for player in gs.players:
            player.daily_done = {"Fishing": False, "Gathering": False, "Hunting": False}
            # Fully restore health
            player.hp = player.max_hp
            # Reset daily flags
            player.double_xp_today = False
            player.plus1_dmg_today = False
        
        # Reset quest completion flag
        gs.completed_quest_today = False
        
        # Regenerate market, quests, and blacksmith recipes
        refresh_daily(gs)
        
        print(f"\nYou wake up refreshed on Day {gs.day}!")
        print("All daily activities have been reset.")
        print("The market and blacksmith have new items available.")
        print("All players' health has been fully restored.")
        
    elif choice == '2':
        print("You decide not to rest and leave the inn.")

def tavern(gs: GameState):
    print("\n=== Tavern ===")
    print("Welcome to the Drunken Boar. Which player is visiting?")
    
    # Show player selection if multiple human players
    human_players = [p for p in gs.players if not p.is_npc]
    if len(human_players) > 1:
        print("\nWhich player is visiting the tavern?")
        for i, player in enumerate(human_players, 1):
            print(f"{i}) {player.name}")
        choice = choice_1to5(f"Choose 1-{len(human_players)}: ")
        try:
            p = human_players[int(choice) - 1]
        except (ValueError, IndexError):
            print("Invalid selection.")
            return
    else:
        p = human_players[0] if human_players else gs.players[0]
    
    print(f"\n{p.name} enters the tavern.")
    print("What would you like to do?")
    print("1) Drinks — Buy buffs")
    print("2) Dice Game — Bet gold (best 2 of 3 d20)")
    print("3) Blackjack — Bet gold")
    print("4) Hooded Man — Rare goods & pets")
    print("5) Back")
    pick = choice_1to5("Choose 1-5: ")
    # Drinks
    if pick == '1':
        print("\nDrinks available:")
        i = 1
        idx = {}
        for name, info in TAVERN_DRINKS.items():
            print(f"{i}) {name} — {info['price']}g")
            idx[str(i)] = (name, info)
            i += 1
        print(f"{i}) Back")
        choice = ask("Choose a drink to buy: ").strip()
        if choice == str(i) or choice.lower() == 'back':
            return
        if choice not in idx:
            print("Invalid selection.")
            return
        name, info = idx[choice]
        gold = p.inventory.get("Gold", {"qty":0})["qty"]
        if gold < info["price"]:
            print("Not enough Gold.")
            return
        ensure_item(p.inventory, "Gold", "Common", -info["price"])
        if info["effect"] == "2x_xp":
            p.double_xp_today = True
        if info["effect"] == "+1_dmg":
            p.plus1_dmg_today = True
        print(f"You drink the {name}.")
        save_game(gs)
        return
    # Dice Game
    if pick == '2':
        play_dice_game(gs, p)
        return
    # Blackjack
    if pick == '3':
        play_blackjack(gs, p)
        return
    # Hooded Man
    if pick == '4':
        hooded_man(gs, p)
        return
    return


def play_dice_game(gs: GameState, p: Character):
    print("\n=== Dice Game — Best 2 of 3 d20 ===")
    gold = p.inventory.get("Gold", {"qty":0})["qty"]
    if gold <= 0:
        print("You have no Gold to bet.")
        return
    amt_s = ask(f"Enter bet amount (1-{gold}): ").strip()
    if not amt_s.isdigit():
        print("Invalid amount.")
        return
    bet = int(amt_s)
    if bet < 1 or bet > gold:
        print("Invalid bet.")
        return
    rounds = 0
    player_wins = 0
    npc_wins = 0
    while rounds < 3 and player_wins < 2 and npc_wins < 2:
        rounds += 1
        proll = player_or_gm_roll(gs, 20, label='dice game')
        nroll = roll_dice(20)
        print(f"You rolled: {proll}  NPC rolled: {nroll}")
        if proll > nroll:
            player_wins += 1
            print("Round win!")
        elif nroll > proll:
            npc_wins += 1
            print("Round lose.")
        else:
            print("Round tied.")
    if player_wins > npc_wins:
        ensure_item(p.inventory, "Gold", "Common", bet)
        print(f"You win! You gain {bet}g.")
    elif player_wins == npc_wins:
        print("The match is a draw. No gold changes hands.")
    else:
        ensure_item(p.inventory, "Gold", "Common", -bet)
        print(f"You lose. You lose {bet}g.")
    save_game(gs)


def play_blackjack(gs: GameState, p: Character):
    print("\n=== Blackjack ===")
    gold = p.inventory.get("Gold", {"qty":0})["qty"]
    if gold <= 0:
        print("No gold to bet.")
        return
    bet_s = ask(f"Enter bet amount (1-{gold}): ").strip()
    if not bet_s.isdigit():
        print("Invalid bet.")
        return
    bet = int(bet_s)
    if bet < 1 or bet > gold:
        print("Invalid bet.")
        return
    # Single deck with suits and ranks
    suits = ['♠','♥','♦','♣']
    ranks = [1,2,3,4,5,6,7,8,9,10,11,12,13]  # 1=Ace,11=J,12=Q,13=K
    deck = [(r,s) for r in ranks for s in suits]
    random.shuffle(deck)

    def draw(hand):
        card = deck.pop()
        hand.append(card)

    def card_value(rank: int) -> int:
        if rank == 1:
            return 1
        if rank >= 11:
            return 10
        return rank

    def score(hand):
        vals = [card_value(r) for r,_ in hand]
        s = sum(vals)
        # treat any Ace as 11 when beneficial (add 10 for one ace if possible)
        if any(r == 1 for r,_ in hand) and s + 10 <= 21:
            s += 10
        return s

    def fmt_card(c):
        r, s = c
        name = {1:'A',11:'J',12:'Q',13:'K'}.get(r, str(r))
        return f"{name}{s}"

    def fmt_hand(hand):
        return '[' + ', '.join(fmt_card(c) for c in hand) + ']'

    player_hand = []
    dealer_hand = []
    draw(player_hand); draw(dealer_hand); draw(player_hand); draw(dealer_hand)
    # Check for split possible (same rank)
    can_split = (len(player_hand) == 2 and player_hand[0][0] == player_hand[1][0] and bet*2 <= gold)
    while True:
        print(f"Your hand: {fmt_hand(player_hand)} (score {score(player_hand)})  Dealer shows: {fmt_card(dealer_hand[0])}")
        # Options limited to 1-5; map: 1) Hit 2) Stand 3) Double Down 4) Split (if allowed) 5) Surrender
        print("1) Hit")
        print("2) Stand")
        print("3) Double Down")
        print("4) Split")
        print("5) Surrender")
        opt = choice_1to5("Choose 1-5: ")
        if opt == '1':
            draw(player_hand)
            if score(player_hand) > 21:
                print(f"You busted with {score(player_hand)}! Hand: {fmt_hand(player_hand)}")
                ensure_item(p.inventory, "Gold", "Common", -bet)
                save_game(gs); return
            continue
        elif opt == '2':
            break
        elif opt == '3':
            # double down: take one card, double bet
            if bet*2 > gold:
                print("Not enough gold to double down.")
                continue
            draw(player_hand)
            bet *= 2
            if score(player_hand) > 21:
                print(f"You busted with {score(player_hand)}! Hand: {fmt_hand(player_hand)}")
                ensure_item(p.inventory, "Gold", "Common", -bet)
                save_game(gs); return
            break
        elif opt == '4':
            if not can_split:
                print("Cannot split.")
                continue
            # very basic split: play first hand only for now
            print("Split not fully supported in this quick mode. Skipping.")
            continue
        else:
            print("You surrender. Lose half your bet.")
            loss = bet//2
            ensure_item(p.inventory, "Gold", "Common", -loss)
            save_game(gs); return
    # Dealer plays
    while score(dealer_hand) < 17:
        draw(dealer_hand)
    pscore = score(player_hand); dscore = score(dealer_hand)
    print(f"Final — You: {fmt_hand(player_hand)} ({pscore})  Dealer: {fmt_hand(dealer_hand)} ({dscore})")
    if dscore > 21 or pscore > dscore:
        ensure_item(p.inventory, "Gold", "Common", bet)
        print(f"You win {bet}g!")
    elif pscore == dscore:
        print("Push — bet returned.")
    else:
        ensure_item(p.inventory, "Gold", "Common", -bet)
        print(f"You lose {bet}g.")
    save_game(gs)


# Generate a pool of 100 pets by combining adjectives and creatures.
# This keeps the list varied without manually listing 100 entries.
PETS = [
    {"name": "Amber Fox", "hp": 10, "attack": "Ember Paw (1d6)"},
    {"name": "Iron Hound", "hp": 16, "attack": "Bite (1d8)"},
    {"name": "Moon Owl", "hp": 8, "attack": "Swoop (1d4)"},
    {"name": "Moss Tortoise", "hp": 22, "attack": "Shell Bash (1d4)"},
    {"name": "Willow Sprite", "hp": 6, "attack": "Peck (1d4)"},
    {"name": "Crimson Lynx", "hp": 12, "attack": "Pounce (1d6)"},
    {"name": "Stone Drake", "hp": 26, "attack": "Charge (1d8)"},
    {"name": "Mist Toad", "hp": 10, "attack": "Splash (1d4)"},
    {"name": "Starlight Sparrow", "hp": 6, "attack": "Peck (1d4)"},
    {"name": "Gilded Raven", "hp": 9, "attack": "Peck (1d4)"},
    {"name": "Duskwolf", "hp": 14, "attack": "Claw (1d6)"},
    {"name": "Silver Badger", "hp": 13, "attack": "Bite (1d6)"},
    {"name": "Ember Kitsune", "hp": 11, "attack": "Ember Paw (1d6)"},
    {"name": "River Ferret", "hp": 9, "attack": "Nibble (1d4)"},
    {"name": "Iron Boar", "hp": 18, "attack": "Tusk Gore (1d8)"},
    {"name": "Shadow Imp", "hp": 8, "attack": "Dark Jab (1d6)"},
    {"name": "Hearth Cat", "hp": 10, "attack": "Scratch (1d4)"},
    {"name": "Storm Falcon", "hp": 12, "attack": "Swoop (1d4)"},
    {"name": "Thorn Hare", "hp": 8, "attack": "Kick (1d4)"},
    {"name": "Sunstag", "hp": 20, "attack": "Hoof Strike (1d6)"},
    {"name": "Night Moth", "hp": 6, "attack": "Dust Puff (1d4)"},
    {"name": "Bramble Rat", "hp": 7, "attack": "Bite (1d4)"},
    {"name": "Swift Squirrel", "hp": 7, "attack": "Scurry (1d4)"},
    {"name": "Ice Otter", "hp": 11, "attack": "Bash (1d6)"},
    {"name": "Ash Salamander", "hp": 12, "attack": "Ember Tongue (1d6)"},
    {"name": "Copper Serpent", "hp": 14, "attack": "Bite (1d6)"},
    {"name": "Golden Foal", "hp": 16, "attack": "Kick (1d6)"},
    {"name": "Ember Wyrm", "hp": 28, "attack": "Flame Lash (1d8)"},
    {"name": "Breeze Hawk", "hp": 10, "attack": "Gale Cry (1d4)"},
    {"name": "Crystal Bat", "hp": 8, "attack": "Sonic Bite (1d4)"},
    {"name": "Thornback Tortoise", "hp": 24, "attack": "Spike Bash (1d4)"},
    {"name": "Glimmer Fox", "hp": 11, "attack": "Illume Paw (1d6)"},
    {"name": "Bronze Badger", "hp": 14, "attack": "Burrow Bite (1d6)"},
    {"name": "Pewter Raven", "hp": 9, "attack": "Caw (1d4)"},
    {"name": "Marble Ram", "hp": 18, "attack": "Headbutt (1d6)"},
    {"name": "Velvet Panther", "hp": 16, "attack": "Pounce (1d6)"},
    {"name": "Coal Pup", "hp": 10, "attack": "Bite (1d6)"},
    {"name": "Lichen Frog", "hp": 9, "attack": "Tongue Lash (1d4)"},
    {"name": "Mist Lynx", "hp": 13, "attack": "Claw (1d6)"},
    {"name": "Palm Monkey", "hp": 10, "attack": "Grab (1d4)"},
    {"name": "Dune Lizard", "hp": 11, "attack": "Tail Whip (1d4)"},
    {"name": "Zephyr Drake", "hp": 22, "attack": "Wind Bite (1d8)"},
    {"name": "Salt Gull", "hp": 8, "attack": "Peck (1d4)"},
    {"name": "Fallow Deer", "hp": 14, "attack": "Stomp (1d6)"},
    {"name": "Mirror Cat", "hp": 9, "attack": "Blur Swipe (1d4)"},
    {"name": "Pyre Salamander", "hp": 13, "attack": "Flame Spit (1d6)"},
    {"name": "Stone Nighthawk", "hp": 15, "attack": "Swoop (1d6)"},
    {"name": "Willow Wisp", "hp": 7, "attack": "Flicker (1d4)"},
    {"name": "River Drake", "hp": 20, "attack": "Aqua Lash (1d8)"},
    {"name": "Slate Tortoise", "hp": 26, "attack": "Shell Slam (1d4)"},
    {"name": "Ember Pupa", "hp": 6, "attack": "Spark (1d4)"},
    {"name": "Glass Finch", "hp": 6, "attack": "Sharp Peck (1d4)"},
    {"name": "Shadow Ferret", "hp": 10, "attack": "Shadow Bite (1d6)"},
    {"name": "Thorn Boar", "hp": 18, "attack": "Gore (1d8)"},
    {"name": "Frost Pup", "hp": 11, "attack": "Chill Bite (1d6)"},
    {"name": "Sable Moth", "hp": 6, "attack": "Wing Dust (1d4)"},
    {"name": "Sun Sparrow", "hp": 7, "attack": "Radiant Peck (1d4)"},
    {"name": "Ironclaw Crab", "hp": 14, "attack": "Clamp (1d6)"},
    {"name": "Brine Eel", "hp": 12, "attack": "Electro Shock (1d6)"},
    {"name": "Glade Stag", "hp": 18, "attack": "Antler Toss (1d6)"},
    {"name": "Copper Toad", "hp": 10, "attack": "Spit (1d4)"},
    {"name": "Nightfox", "hp": 13, "attack": "Sneak Bite (1d6)"},
    {"name": "Silverwing Hawk", "hp": 11, "attack": "Dive (1d6)"},
    {"name": "Ember Badger", "hp": 14, "attack": "Flame Scratch (1d6)"},
    {"name": "Gloom Rat", "hp": 6, "attack": "Nibble (1d4)"},
    {"name": "Meadow Hare", "hp": 8, "attack": "Kick (1d4)"},
    {"name": "Storm Goat", "hp": 15, "attack": "Butt (1d6)"},
    {"name": "Ash Crow", "hp": 8, "attack": "Caw (1d4)"},
    {"name": "Coral Hermit", "hp": 12, "attack": "Pinch (1d6)"},
    {"name": "Jet Viper", "hp": 13, "attack": "Venom Bite (1d6)"},
    {"name": "Dusk Panther", "hp": 17, "attack": "Pounce (1d6)"},
    {"name": "Gale Lynx", "hp": 13, "attack": "Gust Claw (1d6)"},
    {"name": "Pebble Drake", "hp": 20, "attack": "Rock Bite (1d8)"},
    {"name": "Honeybee Sprite", "hp": 5, "attack": "Sting (1d4)"},
    {"name": "Vine Serpent", "hp": 15, "attack": "Constrict (1d6)"},
    {"name": "Frost Moth", "hp": 6, "attack": "Chill Dust (1d4)"},
    {"name": "Blight Toad", "hp": 11, "attack": "Rot Spit (1d6)"},
    {"name": "Lantern Beetle", "hp": 9, "attack": "Glow Lash (1d4)"},
    {"name": "Marble Crab", "hp": 14, "attack": "Claw (1d6)"},
    {"name": "Willow Pony", "hp": 16, "attack": "Hoof (1d6)"},
    {"name": "Bronze Fox", "hp": 12, "attack": "Bite (1d6)"},
    {"name": "Scarlet Sparrow", "hp": 7, "attack": "Pierce Peck (1d4)"},
    {"name": "Wisp Pup", "hp": 9, "attack": "Ethereal Nudge (1d4)"},
    {"name": "Obsidian Toad", "hp": 13, "attack": "Black Spit (1d6)"},
    {"name": "Sun Moth", "hp": 6, "attack": "Solar Dust (1d4)"},
    {"name": "Bramble Fox", "hp": 11, "attack": "Thorn Bite (1d6)"},
    {"name": "Cloud Lamb", "hp": 12, "attack": "Puff (1d4)"},
    {"name": "Thornwing Bat", "hp": 9, "attack": "Wing Jab (1d4)"},
    {"name": "Soot Sparrow", "hp": 6, "attack": "Smudge Peck (1d4)"},
    {"name": "Zephyr Cat", "hp": 10, "attack": "Wind Swipe (1d6)"},
    {"name": "Mossback Hare", "hp": 9, "attack": "Burrow Kick (1d4)"},
    {"name": "Citrine Finch", "hp": 6, "attack": "Spark Peck (1d4)"},
    {"name": "Nether Imp", "hp": 10, "attack": "Curse Jab (1d6)"},
    {"name": "Dapple Doe", "hp": 14, "attack": "Prance Kick (1d6)"},
    {"name": "Ember Owl", "hp": 11, "attack": "Flame Glare (1d6)"},
    {"name": "Silver Stallion", "hp": 24, "attack": "Gallop Crush (1d8)"},
    {"name": "Slate Fox", "hp": 12, "attack": "Stony Bite (1d6)"},
    {"name": "Verdant Tortoise", "hp": 28, "attack": "Vine Slam (1d4)"},
    {"name": "Luminous Raven", "hp": 9, "attack": "Light Peck (1d4)"},
]


def hooded_man(gs: GameState, p: Character):
    print("\n=== Hooded Man ===")
    print("1) Buy random attack/spell (1000g)")
    print("2) Buy a pet (1000g)")
    print("3) Rumors")
    print("4) Back")
    pick = choice_1to5("Choose 1-4: ")
    if pick == '4':
        return
    gold = p.inventory.get("Gold", {"qty":0})["qty"]
    if pick == '1':
        if gold < 1000:
            print("Not enough Gold.")
            return
        ensure_item(p.inventory, "Gold", "Common", -1000)
        # grant a random 'attack' as simple string stored in inventory as item
        att = random.choice(["Flaming Strike","Shadow Grasp","Arcane Bolt","Thunder Clap","Vampiric Touch"])
        ensure_item(p.inventory, att, "Rare", 1)
        print(f"You purchase a mysterious technique: {att} (stored in inventory).")
        save_game(gs)
        return
    if pick == '2':
        if gold < 1000:
            print("Not enough Gold.")
            return
        # ensure only one pet at a time: check inventory for pet marker
        for it in list(p.inventory.keys()):
            if it.startswith("Pet:"):
                print("You already have a pet. Release it before buying another.")
                return
        # Present 10 random pets to choose from
        options = random.sample(PETS, min(10, len(PETS)))
        print("\nThe hooded man reveals several cages — choose a pet to buy for 1000g:")
        for i, pet in enumerate(options, start=1):
            print(f"{i}) {pet['name']} — {pet['attack']} (HP {pet['hp']})")
        print(f"{len(options)+1}) Back")
        choice = ask(f"Choose 1-{len(options)+1}: ").strip()
        if not choice.isdigit():
            print("Invalid selection.")
            return
        ci = int(choice)
        if ci == len(options) + 1:
            return
        if ci < 1 or ci > len(options):
            print("Invalid selection.")
            return
        pet = options[ci-1]
        # complete purchase
        ensure_item(p.inventory, "Gold", "Common", -1000)
        pname = f"Pet:{pet['name']}"
        ensure_item(p.inventory, pname, "Rare", 1)
        p.pet = pet.copy()
        print(f"You acquired a pet: {pet['name']} — {pet['attack']} (HP {pet['hp']}).")
        save_game(gs)
        return
    if pick == '3':
        print("You ask about rumors. Roll d20 to see if a rumor is available.")
        r = player_or_gm_roll(gs, 20, label='rumor')
        print(f"You rolled: {r}")
        if r >= 19:
            # generate a rumor mission
            rumor = random.choice(["A bandit caravan hides a Prismatic Core nearby.", "A missing scholar sought a Starbound Staff in the ruins.", "A lord lost an ancient crown in the deep caves."])
            print(f"Rumor discovered: {rumor}")
            # create a simple quest entry
            q = {'name': 'Rumor: ' + rumor[:40], 'rec': max(1, p.level), 'enemies': [('Rumor Thug', 20, 1)]}
            gs.daily_quests.append(q)
            save_game(gs)
        else:
            print("No rumor found.")
        return

def dungeons(gs: GameState):
    print("\n=== Dungeons ===")
    print("Choose dungeon depth:")
    print("1) 5 floors")
    print("2) 10 floors")
    print("3) 15 floors")
    choice = choice_1to5("Choose 1-3: ")
    if choice not in {'1','2','3'}:
        print("Cancelled.")
        return
    floors = { '1':5, '2':10, '3':15 }[choice]
    print(f"Entering a {floors}-floor dungeon. Enemies will be within ±1 level of the party (or same level). Good luck!")

    # Determine base level (highest player level)
    base_lvl = max((p.level for p in gs.players), default=1)

    # For each floor, generate either a wave of enemies or a boss (every 5th floor)
    for floor in range(1, floors+1):
        print(f"\n--- Floor {floor} ---")
        
        # Check if this is a boss floor (every 5th floor)
        is_boss_floor = (floor % 5 == 0)
        
        if is_boss_floor:
            # Boss floor - single powerful boss
            boss_lvl = random.randint(max(1, base_lvl-1), max(2, base_lvl+2))  # Bosses are slightly stronger
            boss_names = [
                f"Floor {floor} Guardian", f"Dungeon Warden {floor//5}", f"Ancient Sentinel", 
                f"Shadow Lord", f"Crystal Golem", f"Flame Wraith", f"Ice Behemoth",
                f"Stone Titan", f"Void Stalker", f"Bone King"
            ]
            boss_name = random.choice(boss_names)
            boss_hp = 40 + boss_lvl * 15  # Bosses have more HP
            boss = {'name': boss_name, 'hp': boss_hp, 'max_hp': boss_hp, 'level': boss_lvl, 'dmg': enemy_damage_for(boss_name, boss_lvl)}
            print(f"🔥 BOSS FLOOR! A powerful boss blocks your path: {boss_name} (Lv{boss_lvl}) — {boss_hp} HP")
            res = start_combat(gs, gs.players, [boss])
            if res == 'defeat':
                handle_party_defeat(gs)
                return
            elif res != 'victory':
                print("You leave the dungeon.")
                return

            # Boss defeated: spawn a chest that requires a d20 > 10 to open
            print("🎉 Boss defeated! A locked treasure chest appears!")
            print("You must roll a d20 and beat 10 to pick the lock.")
            roll = player_or_gm_roll(gs, 20, label='lockpick')
            print(f"Lockpick roll: {roll}")
            if roll > 10:
                # success — give a better reward
                surviving_players = [pl for pl in gs.players if pl.hp > 0]
                max_wisdom = max(pl.wisdom for pl in surviving_players) if surviving_players else 10
                drop = chest_gear_drop(gs, boss_lvl, max_wisdom)
                if drop:
                    # chest gives 1-3 of the dropped item
                    qty = random.randint(1,3)
                    if gs.shared_inventory:
                        # Shared inventory: give to first player
                        add_equipment_drop(gs.players[0], drop['name'], drop['rarity'], qty, level=1)  # All chest drops start at level 1
                    else:
                        # Separate inventories: give to first player (chest opener)
                        add_equipment_drop(gs.players[0], drop['name'], drop['rarity'], qty, level=1)  # All chest drops start at level 1
                    print(f"Chest opened! You found {qty}x {format_item(drop['name'], drop['rarity'])}.")
            else:
                print("Lockpick failed. The chest remains sealed.")
        else:
            # Regular floor - wave of enemies
            # Number of enemies scales with floor: 2-4 enemies base, +1 every 3 floors
            base_enemy_count = 2 + (floor // 3)
            enemy_count = random.randint(base_enemy_count, base_enemy_count + 2)
            
            enemies = []
            enemy_types = ['Goblin', 'Skulker', 'Cave Wolf', 'Bone Guard', 'Cultist', 'Lurker', 
                          'Shadow Rat', 'Stone Beetle', 'Fungal Spore', 'Dark Bat', 'Tunnel Worm']
            
            for i in range(enemy_count):
                # enemy level is base_lvl +/-1 or same; clamp to 1..
                lvl = random.randint(max(1, base_lvl-1), max(1, base_lvl+1))
                # Add some variety to enemy names for the wave
                ename = random.choice(enemy_types)
                if enemy_count > 1:
                    ename += f" #{i+1}"
                hp = 10 + lvl * 5
                enemies.append({'name': ename, 'hp': hp, 'max_hp': hp, 'level': lvl, 'dmg': enemy_damage_for(ename, lvl)})
            
            print(f"⚔️ Enemy wave incoming! {enemy_count} enemies approach!")
            for enemy in enemies:
                print(f"  - {enemy['name']} (Lv{enemy['level']}) — {enemy['hp']} HP")
                
            res = start_combat(gs, gs.players, enemies)
            if res == 'defeat':
                handle_party_defeat(gs)
                return
            elif res != 'victory':
                print("You leave the dungeon.")
                return

    # Dungeon complete
    boss_floors_cleared = floors // 5
    print(f"\n🎉 DUNGEON CLEARED! 🎉")
    print(f"You survived {floors} floors of enemy waves and defeated {boss_floors_cleared} boss(es)!")
    print("The dungeon's treasures are now yours!")
    
    # reward: buffed XP/gold for clearing (per floor)
    xp_total = floors * 40
    gold_total = floors * 25
    
    # All players get XP
    for player in gs.players:
        award_xp(player, gs, xp_total)
    
    # Gold distribution based on inventory system
    if gs.shared_inventory:
        # Shared inventory: give full gold to first player
        ensure_item(gs.players[0].inventory, 'Gold', 'Common', gold_total)
        print(f"Party earned {xp_total} XP each and {gold_total}g total for clearing the dungeon.")
    else:
        # Separate inventories: split gold equally among all players
        gold_per_player = gold_total // len(gs.players)
        for player in gs.players:
            ensure_item(player.inventory, 'Gold', 'Common', gold_per_player)
        print(f"Each player earned {xp_total} XP and {gold_per_player}g for clearing the dungeon.")
    gs.completed_quest_today = True

def main():
    # Check if we're running as an executable (PyInstaller creates sys.frozen)
    is_executable = getattr(sys, 'frozen', False)
    
    # Start GUI mode by default if running as executable, or if --gui flag is passed
    use_gui = is_executable or (len(sys.argv) > 1 and sys.argv[1] == "--gui")
    
    if use_gui and GUI_AVAILABLE:
        if start_gui_mode():
            return
        else:
            print("GUI mode failed, falling back to console mode...")
    elif use_gui and not GUI_AVAILABLE:
        print("GUI mode requested but tkinter not available. Using console mode.")
    
    # Console mode
    gs = GameState()
    pick_dice(gs)
    pick_color(gs)
    human_count, npc_count = pick_party(gs)
    pick_difficulty(gs)
    pick_players_and_inventory(gs, human_count, npc_count)
    refresh_daily(gs)
    # Give starting gold to players if none
    if gs.players:  # Make sure we have players
        if gs.shared_inventory:
            # For shared inventory, give gold to first player
            if "Gold" not in gs.players[0].inventory:
                ensure_item(gs.players[0].inventory, "Gold", "Common", 100)
        else:
            # For separate inventories, give each human player starting gold
            for p in gs.players:
                if not p.is_npc and "Gold" not in p.inventory:
                    ensure_item(p.inventory, "Gold", "Common", 100)
    print("\nSetup complete — entering town.")
    town_menu(gs)

if __name__ == "__main__":
    main()
