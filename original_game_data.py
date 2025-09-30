#!/usr/bin/env python3
"""
Original Game Data
Core data structures extracted from the original TextBase RPG
"""

# Race definitions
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
    "Githzerai":"Monastic psions of limbo's stillness.",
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

# Class definitions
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

# Weapon lists
MELEE_WEAPONS = [
    "Club","Great Club","Dagger","Short Sword","Long Sword","Great Sword","Rapier","Halberd","Lance",
    "Light Hammer","Warhammer","Hand Axe","Battle Axe","Great Axe","Javelin","Maul","Morningstar","Pike",
    "Scimitar","Trident","War Pick","Whip","Mace","Quarterstaff","Sickle","Spear","Flail","Glaive"
]

RANGED_WEAPONS = ["Hand Crossbow","Crossbow","Short Bow","Long Bow","Dart","Blowgun","Slingshot"]

# Weapon damage dice
WEAPON_BASE_DICE = {
    "Dagger":4, "Short Sword":6, "Long Sword":8, "Great Sword":12, "Rapier":8,
    "Warhammer":10, "Battle Axe":10, "Great Axe":12, "Maul":12, "Spear":6,
    "Quarterstaff":6, "Mace":6, "Halberd":10, "Glaive":10, "Pike":10,
    "Club":4, "Great Club":8, "Light Hammer":4, "Hand Axe":6, "Javelin":6,
    "Morningstar":8, "Scimitar":6, "Trident":6, "War Pick":8, "Whip":4, "Sickle":4, "Flail":8,
    "Lance":10,
    "Hand Crossbow":6, "Crossbow":8, "Short Bow":6, "Long Bow":8, "Dart":4, "Blowgun":4, "Slingshot":4,
}

# Racial stat bonuses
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
    "Human": {"str": 1, "dex": 1, "con": 1, "int": 1, "wis": 1, "cha": 1, "ability": "Adaptable Fighter: +1 to any attack or damage roll (once per battle)"}
}

# Class stat bonuses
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

# Simplified armor system for multiplayer
ARMOR_ITEMS = {
    "Common": [
        {"name": "Leather Jerkin", "stats": {"strength": 1}},
        {"name": "Padded Vest", "stats": {"dexterity": 1}},
        {"name": "Cloth Robes", "stats": {"constitution": 1}},
        {"name": "Traveler's Cloak", "stats": {"intelligence": 1}},
        {"name": "Hunter's Vest", "stats": {"wisdom": 1}},
        {"name": "Merchant's Coat", "stats": {"charisma": 1}},
        {"name": "Sturdy Tunic", "stats": {"max_hp": 5}},
        {"name": "Simple Bracers", "stats": {"strength": 1}},
        {"name": "Light Padding", "stats": {"dexterity": 1}},
        {"name": "Wool Garments", "stats": {"constitution": 1}}
    ],
    "Uncommon": [
        {"name": "Quality Leather", "stats": {"strength": 2}},
        {"name": "Reinforced Vest", "stats": {"dexterity": 2}},
        {"name": "Studded Jerkin", "stats": {"constitution": 2}},
        {"name": "Enchanted Robes", "stats": {"intelligence": 2}},
        {"name": "Mystic Cloak", "stats": {"wisdom": 2}},
        {"name": "Elegant Coat", "stats": {"charisma": 2}},
        {"name": "Vitality Armor", "stats": {"max_hp": 12}},
        {"name": "Warrior's Bracers", "stats": {"strength": 2}},
        {"name": "Agile Padding", "stats": {"dexterity": 2}},
        {"name": "Endurance Vest", "stats": {"constitution": 2}}
    ],
    "Rare": [
        {"name": "Masterwork Chainmail", "stats": {"strength": 2, "constitution": 1}},
        {"name": "Shadow Leather", "stats": {"dexterity": 3}},
        {"name": "Fortified Plate", "stats": {"constitution": 2, "max_hp": 10}},
        {"name": "Arcane Vestments", "stats": {"intelligence": 2, "wisdom": 1}},
        {"name": "Celestial Robes", "stats": {"wisdom": 3}},
        {"name": "Royal Regalia", "stats": {"charisma": 2, "intelligence": 1}},
        {"name": "Lifeward Armor", "stats": {"max_hp": 20}},
        {"name": "Berserker's Mail", "stats": {"strength": 2, "dexterity": 1}},
        {"name": "Phantom Cloak", "stats": {"dexterity": 2, "wisdom": 1}},
        {"name": "Ironhide Vest", "stats": {"constitution": 3}}
    ],
    "Epic": [
        {"name": "Dragonscale Mail", "stats": {"strength": 3, "constitution": 2}},
        {"name": "Voidwalker Leather", "stats": {"dexterity": 4}},
        {"name": "Aegis Plate", "stats": {"constitution": 3, "max_hp": 20}},
        {"name": "Astral Vestments", "stats": {"intelligence": 3, "wisdom": 2}},
        {"name": "Divine Mantle", "stats": {"wisdom": 4}},
        {"name": "Empress Regalia", "stats": {"charisma": 3, "intelligence": 2}},
        {"name": "Eternal Vigor Mail", "stats": {"max_hp": 30}},
        {"name": "Warlord's Plate", "stats": {"strength": 3, "charisma": 1}},
        {"name": "Ghoststep Armor", "stats": {"dexterity": 3, "wisdom": 2}},
        {"name": "Adamant Vest", "stats": {"constitution": 4}}
    ],
    "Legendary": [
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
        {"name": "Armor of Absolute Power", "stats": {"strength": 6, "constitution": 5, "dexterity": 4, "charisma": 3, "max_hp": 50}},
        {"name": "Cosmic Transcendence Mail", "stats": {"intelligence": 6, "wisdom": 5, "charisma": 4, "constitution": 3, "max_hp": 40}},
        {"name": "Reality Shaper's Plate", "stats": {"strength": 5, "dexterity": 5, "constitution": 4, "intelligence": 3, "wisdom": 3, "max_hp": 35}},
        {"name": "Divine Avatar Vestments", "stats": {"wisdom": 6, "charisma": 5, "intelligence": 4, "constitution": 4, "max_hp": 45}},
        {"name": "Omnipotent Guardian Aegis", "stats": {"constitution": 6, "strength": 5, "wisdom": 4, "dexterity": 3, "charisma": 3, "max_hp": 60}}
    ]
}

# Simplified jewelry system
JEWELRY_ITEMS = {
    "Common": {
        "necklaces": [
            {"name": "Simple Chain", "stats": {"strength": 1}},
            {"name": "Leather Cord", "stats": {"dexterity": 1}},
            {"name": "Iron Pendant", "stats": {"constitution": 1}},
            {"name": "Copper Amulet", "stats": {"intelligence": 1}},
            {"name": "Wooden Symbol", "stats": {"wisdom": 1}},
            {"name": "Glass Bead Necklace", "stats": {"charisma": 1}},
            {"name": "Health Charm", "stats": {"max_hp": 3}}
        ],
        "rings": [
            {"name": "Iron Band", "stats": {"strength": 1}},
            {"name": "Copper Ring", "stats": {"dexterity": 1}},
            {"name": "Brass Ring", "stats": {"constitution": 1}},
            {"name": "Silver Ring", "stats": {"intelligence": 1}},
            {"name": "Stone Ring", "stats": {"wisdom": 1}},
            {"name": "Wooden Ring", "stats": {"charisma": 1}},
            {"name": "Health Band", "stats": {"max_hp": 3}}
        ]
    }
}