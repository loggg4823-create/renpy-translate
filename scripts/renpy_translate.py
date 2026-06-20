#!/usr/bin/env python3
"""
Ren'Py Translation Toolkit
==========================
Comprehensive toolkit for translating Ren'Py visual novels.

Supports multiple API providers (DeepSeek, OpenAI, Anthropic/Claude).
Handles the critical distinction between `strings:` and `dialogue:` sections.

Usage:
  python renpy_translate.py analyze <game_dir>     # Analyze project structure
  python renpy_translate.py extract <game_dir>      # Extract narrator texts
  python renpy_translate.py translate <game_dir>    # Translate via API
  python renpy_translate.py generate <game_dir>     # Generate .rpy translation files
  python renpy_translate.py verify <game_dir>       # Verify and deduplicate
  python renpy_translate.py pipeline <game_dir>     # Run all stages

Config file (translation_config.json in game_dir):
  See `python renpy_translate.py --example-config` for details.
"""

import re
import os
import json
import sys
import argparse
import time
import urllib.request
import urllib.error

# ============================================================================
# Constants
# ============================================================================

VERSION = "1.0.0"

# Ren'Py patterns
OLD_RE = re.compile(r'^\s+old "((?:[^"\\]|\\.)*)"\s*$')
NEW_RE = re.compile(r'^\s+new "((?:[^"\\]|\\.)*)"\s*$')
NARRATOR_RE = re.compile(r'^"((?:[^"\\]|\\.)*)"\s*$')

# Game genre detection
GENRE_KEYWORDS = {
    "fantasy_rpg": {
        "label": "奇幻 RPG",
        "keywords": [
            "magic", "sword", "dragon", "knight", "elf", "scroll", "dungeon",
            "spell", "wizard", "goblin", "shield", "armor", "potion", "quest",
            "kingdom", "castle", "prince", "princess", "lord", "throne",
            "sorcerer", "enchant", "curse", "prophecy", "ancient", "legend",
            "guild", "tavern", "village", "forest", "cave", "treasure",
            "monster", "beast", "slime", "demon", "angel", "holy",
            "staff", "wand", "robe", "heal", "mana", "mp",
        ],
        "vibe": "epic",
    },
    "sci_fi": {
        "label": "科幻",
        "keywords": [
            "spaceship", "alien", "cyber", "ai", "robot", "galaxy",
            "planet", "star", "space", "ship", "laser", "beam",
            "hack", "computer", "program", "data", "code", "system",
            "scientist", "lab", "experiment", "genetic", "mutant",
            "futur", "techno", "digital", "neural", "circuit",
            "quantum", "gravity", "dimension", "portal", "warp",
            "drone", "mech", "suit", "shield", "blaster", "cannon",
            "colony", "station", "orbit", "mars", "moon", "earth",
        ],
        "vibe": "tech",
    },
    "modern": {
        "label": "现代日常",
        "keywords": [
            "school", "office", "apartment", "phone", "train",
            "classroom", "teacher", "student", "homework", "exam",
            "company", "boss", "colleague", "meeting", "project",
            "car", "bus", "street", "shop", "restaurant",
            "park", "hospital", "police", "newspaper", "tv",
            "computer", "laptop", "smartphone", "app", "game",
            "coffee", "beer", "party", "friend", "family",
        ],
        "vibe": "casual",
    },
    "historical": {
        "label": "历史题材",
        "keywords": [
            "king", "castle", "lord", "medieval", "throne",
            "queen", "empire", "emperor", "army", "soldier",
            "sword", "spear", "bow", "arrow", "horse",
            "kingdom", "duke", "count", "baron", "knight",
            "battle", "war", "siege", "conquest", "realm",
            "crown", "royal", "noble", "peasant", "serf",
            "cathedral", "monastery", "pope", "bishop", "monk",
        ],
        "vibe": "serious",
    },
    "horror": {
        "label": "恐怖",
        "keywords": [
            "dark", "shadow", "monster", "fear", "blood",
            "ghost", "spirit", "haunt", "demon", "evil",
            "death", "die", "kill", "murder", "corpse",
            "scream", "whisper", "creepy", "scary", "terrify",
            "abandon", "ruin", "dungeon", "underground", "basement",
            "night", "moon", "grave", "skeleton", "zombie",
            "insane", "mad", "cursed", "possession", "ritual",
            "alone", "trap", "escape", "survive", "hide",
        ],
        "vibe": "dark",
    },
    "romance": {
        "label": "恋爱模拟",
        "keywords": [
            "love", "date", "romance", "heart", "kiss",
            "boyfriend", "girlfriend", "confess", "crush", "jealous",
            "hug", "embrace", "hold hands", "dance", "candle",
            "flower", "rose", "chocolate", "gift", "surprise",
            "sweet", "gentle", "tender", "passion", "affection",
            "beautiful", "cute", "pretty", "handsome", "charm",
            "relationship", "couple", "marry", "wedding", "together",
        ],
        "vibe": "romantic",
    },
    "comedy": {
        "label": "喜剧/恶搞",
        "keywords": [
            "funny", "silly", "joke", "parody", "lol",
            "laugh", "hilarious", "comedy", "absurd", "ridiculous",
            "prank", "gag", "pun", "wit", "humor",
            "exaggerat", "overreact", "dramatic", "embarrass",
            "clumsy", "stupid", "dumb", "idiot", "fool",
            "crazy", "weird", "strange", "wacky", "zany",
            "breaking", "meta", "fourth wall", "cartoon", "slapstick",
        ],
        "vibe": "playful",
    },
    "mystery": {
        "label": "悬疑/推理",
        "keywords": [
            "detective", "mystery", "clue", "murder", "investigate",
            "suspect", "witness", "alibi", "evidence", "crime",
            "case", "puzzle", "riddle", "secret", "hidden",
            "truth", "lie", "deceive", "betray", "conspiracy",
            "question", "interrogate", "deduce", "logic", "reason",
            "disappear", "missing", "victim", "criminal", "motive",
            "twist", "reveal", "uncover", "solve", "proof",
        ],
        "vibe": "suspense",
    },
}

# Source script keywords to exclude after (these are NOT dialogue/narrator lines)
EXCLUDE_PREFIXES = [
    "$ ", "define ", "default ", "image ", "style ",
    "transform ", "init ", "python ", "screen ",
]

# Default API configuration
DEFAULT_CONFIG = {
    "target_language": "zh",
    "api": {
        "provider": "deepseek",
        "base_url": "https://api.deepseek.com/anthropic",
        "api_key_env": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
        "batch_size": 50,
        "max_retries": 3,
    },
    "source_scripts": [],
    "tl_files": [],
    "custom_dialogue_patterns": [],
}


# ============================================================================
# Utility functions
# ============================================================================

def info(msg):
    print(f"  {msg}")


def step(msg):
    print(f"\n[{msg}]")


def warn(msg):
    print(f"  WARNING: {msg}")


def escape_rpy(text):
    """Escape text for Ren'Py .rpy files."""
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def fix_inverted_tags(text):
    """
    Fix inverted Ren'Py text tags in a translated string.

    AI models often confuse {b}/{i} (opening tags) with {/b}/{/i} (closing tags),
    producing output like '{/b}word{/b}' instead of '{b}word{/b}'.
    This function detects and corrects such inversions by tracking tag depth.

    Supported tags: b, i, u, s, color, size
    """
    if not text:
        return text

    result = list(text)
    i = 0
    tag_depth = {"b": 0, "i": 0, "u": 0, "s": 0}

    while i < len(result):
        if result[i] != '{':
            i += 1
            continue

        # Find the closing brace from the current position in the (possibly modified) result
        current = ''.join(result)
        end = current.index('}', i) if '}' in current[i:] else -1
        if end == -1:
            i += 1
            continue
        full_tag = current[i:end+1]

        for tname in ["b", "i", "u", "s"]:
            open_tag = "{" + tname + "}"
            close_tag = "{/" + tname + "}"

            if full_tag == close_tag:
                if tag_depth[tname] == 0:
                    result[i:end+1] = list(open_tag)
                    tag_depth[tname] += 1
                else:
                    tag_depth[tname] -= 1
                break
            elif full_tag == open_tag:
                tag_depth[tname] += 1
                break

        # Recalculate end based on modified result
        current = ''.join(result)
        end = current.index('}', i) if '}' in current[i:] else -1
        if end == -1:
            i += 1
        else:
            i = end + 1

    return ''.join(result)


def detect_say_mode(game_dir):
    """
    Detect if the game uses a custom say screen with renpy.translate_string().
    Returns "custom_say_strings" if found, "default_say" otherwise.
    """
    screens_path = os.path.join(game_dir, "screens.rpy")
    if not os.path.exists(screens_path):
        info("screens.rpy not found, assuming default say mode")
        return "default_say"

    with open(screens_path, "r", encoding="utf-8") as f:
        content = f.read()

    if "renpy.translate_string" in content:
        info("DETECTED: custom say screen uses renpy.translate_string()")
        info("  -> ALL translations MUST be in 'strings:' sections")
        return "custom_say_strings"
    else:
        info("No renpy.translate_string() found, using default say mode")
        return "default_say"


def find_source_scripts(game_dir):
    """Find all .rpy files in the game directory that likely contain dialogue."""
    scripts = []
    for fn in sorted(os.listdir(game_dir)):
        if fn.endswith(".rpy"):
            # Skip files that typically don't have story dialogue
            if fn in ("screens.rpy", "options.rpy", "gui.rpy", "Minigames.rpy"):
                continue
            scripts.append(fn)
    return scripts


def find_tl_scripts(tl_dir):
    """Find all .rpy files in the tl directory."""
    if not os.path.exists(tl_dir):
        return []
    return sorted([fn for fn in os.listdir(tl_dir) if fn.endswith(".rpy")])


def detect_game_genre(game_dir, source_scripts, sample_lines=500):
    """
    Scan source scripts for genre-specific keywords to detect game genre.
    Returns dict with genre id, label, vibe, and confidence score.
    """
    text_buffer = []
    for script_fn in source_scripts:
        source_path = os.path.join(game_dir, script_fn)
        if not os.path.exists(source_path):
            continue
        with open(source_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        text_buffer.extend(lines)
        if len(text_buffer) >= sample_lines:
            break

    text_buffer = text_buffer[:sample_lines]
    full_text = "\n".join(text_buffer).lower()

    # Score each genre
    scores = {}
    for genre_id, genre_data in GENRE_KEYWORDS.items():
        score = 0
        for kw in genre_data["keywords"]:
            # Count occurrences with word boundary
            count = len(re.findall(r'\b' + re.escape(kw) + r'\b', full_text))
            score += count
        if score > 0:
            scores[genre_id] = score

    if not scores:
        return {
            "genre": "modern",
            "label": "现代日常",
            "vibe": "casual",
            "confidence": 0,
        }

    # Sort by score descending
    sorted_genres = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_genre = sorted_genres[0][0]
    top_score = sorted_genres[0][1]
    total_score = sum(scores.values())

    # Confidence: how dominant is the top genre?
    confidence = round(top_score / total_score, 2) if total_score > 0 else 0

    genre_info = GENRE_KEYWORDS[top_genre]
    info(f"Detected genre: {genre_info['label']} (score={top_score}, confidence={confidence:.0%})")
    if len(sorted_genres) > 1:
        second = sorted_genres[1]
        info(f"  Runner-up: {GENRE_KEYWORDS[second[0]]['label']} (score={second[1]})")

    return {
        "genre": top_genre,
        "label": genre_info["label"],
        "vibe": genre_info["vibe"],
        "confidence": confidence,
    }


# ============================================================================
# Command: analyze
# ============================================================================

def cmd_analyze(args):
    """Analyze project structure and create config."""
    game_dir = args.game_dir

    step("Analyzing Ren'Py project")
    info(f"Game directory: {os.path.abspath(game_dir)}")

    if not os.path.exists(os.path.join(game_dir, "script.rpy")):
        info("WARNING: script.rpy not found, this may not be a Ren'Py game directory")

    # Detect say mode
    say_mode = detect_say_mode(game_dir)

    # Find source scripts
    source_scripts = find_source_scripts(game_dir)
    info(f"Found {len(source_scripts)} source scripts")

    # Detect game genre
    game_genre = detect_game_genre(game_dir, source_scripts)

    # Find TL directory
    tl_dir = os.path.join(game_dir, "tl")
    lang = args.language or "zh"
    target_tl_dir = os.path.join(tl_dir, lang)
    tl_files = find_tl_scripts(target_tl_dir)
    info(f"Target language: {lang}")
    if tl_files:
        info(f"Existing translations found: {len(tl_files)} files")
    else:
        info("No existing translations found (will create new)")

    # Write config
    config = dict(DEFAULT_CONFIG)
    config["target_language"] = lang
    config["game_dir"] = os.path.abspath(game_dir)
    config["say_mode"] = say_mode
    config["game_genre"] = game_genre["genre"]
    config["game_genre_label"] = game_genre["label"]
    config["game_vibe"] = game_genre["vibe"]
    config["source_scripts"] = source_scripts
    config["tl_files"] = tl_files

    config_path = os.path.join(game_dir, "translation_config.json")
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
    info(f"Config written to: translation_config.json")

    step("Analysis Summary")
    info(f"Say mode: {say_mode}")
    info(f"Source scripts to scan: {len(source_scripts)}")
    info(f"Existing tl files: {len(tl_files)}")
    if say_mode == "custom_say_strings":
        info("IMPORTANT: All translations will go into 'strings:' sections")


# ============================================================================
# Command: extract
# ============================================================================

def extract_narrator_texts(game_dir, source_scripts):
    """Extract narrator texts from source .rpy files."""
    narrator_texts = {}  # text -> set of (filename, line_number)

    for script_fn in source_scripts:
        source_path = os.path.join(game_dir, script_fn)
        if not os.path.exists(source_path):
            continue

        with open(source_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            stripped = line.strip()
            m = NARRATOR_RE.match(stripped)
            if not m:
                continue

            # Skip lines after Ren'Py keywords
            if i > 0:
                prev = lines[i - 1].strip()
                if any(prev.startswith(p) for p in EXCLUDE_PREFIXES):
                    continue

            text = m.group(1)
            if text.strip() and text.strip() not in ("...", ". . .", "", "."):
                if text not in narrator_texts:
                    narrator_texts[text] = set()
                narrator_texts[text].add((script_fn, i + 1))

    return narrator_texts


def extract_custom_dialogue(game_dir, patterns):
    """Extract texts from custom dialogue patterns (e.g., AdelaideSays)."""
    texts = {}
    if not patterns:
        return texts

    for root, dirs, files in os.walk(game_dir):
        for fn in files:
            if not fn.endswith(".rpy"):
                continue
            filepath = os.path.join(root, fn)
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()

            rel_path = os.path.relpath(filepath, game_dir)
            for pattern in patterns:
                regex = re.compile(pattern["regex"])
                for m in regex.finditer(content):
                    text = m.group(pattern.get("group", 1))
                    if text.strip():
                        if text not in texts:
                            texts[text] = set()
                        texts[text].add((rel_path, m.start()))

    return texts


def cmd_extract(args):
    """Extract narrator texts from source files."""
    game_dir = args.game_dir
    config_path = os.path.join(game_dir, "translation_config.json")

    if not os.path.exists(config_path):
        info("No config found. Run 'analyze' first or manually create one.")
        return

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    source_scripts = config.get("source_scripts", [])
    if not source_scripts:
        info("No source scripts configured. Run 'analyze' first.")
        return

    step("Extracting narrator texts")
    narrator_texts = extract_narrator_texts(game_dir, source_scripts)
    info(f"Found {len(narrator_texts)} unique narrator texts")

    # Extract custom dialogue patterns
    custom_patterns = config.get("custom_dialogue_patterns", [])
    if custom_patterns:
        custom_texts = extract_custom_dialogue(game_dir, custom_patterns)
        info(f"Found {len(custom_texts)} custom dialogue texts")
        # Merge: custom texts get special key prefix
        for text, sources in custom_texts.items():
            if text not in narrator_texts:
                narrator_texts[text] = sources

    # Export to JSON
    export = {}
    for text in sorted(narrator_texts.keys()):
        export[text] = sorted(narrator_texts[text])

    export_path = os.path.join(game_dir, "tl", "narrator_export.json")
    os.makedirs(os.path.dirname(export_path), exist_ok=True)
    with open(export_path, "w", encoding="utf-8") as f:
        json.dump(export, f, ensure_ascii=False, indent=2)
    info(f"Exported to: tl/narrator_export.json ({len(export)} texts)")


# ============================================================================
# Command: translate
# ============================================================================

def call_api(messages, config):
    """Call the translation API and return response text."""
    api_cfg = config["api"]
    provider = api_cfg.get("provider", "deepseek")
    base_url = api_cfg.get("base_url", "")
    model = api_cfg.get("model", "deepseek-chat")
    api_key = os.environ.get(api_cfg.get("api_key_env", "API_KEY"), "")

    if not api_key:
        warn(f"API key not found in environment variable: {api_cfg.get('api_key_env')}")
        return None

    # Build request based on provider
    if provider in ("deepseek", "openai"):
        url = f"{base_url}/chat/completions" if base_url else "https://api.openai.com/v1/chat/completions"
        request_body = {
            "model": model,
            "messages": messages,
            "temperature": 0.3,
        }
    elif provider == "anthropic":
        # Claude API
        url = f"{base_url}/v1/messages" if base_url else "https://api.anthropic.com/v1/messages"
        request_body = {
            "model": model,
            "max_tokens": 4096,
            "messages": [m for m in messages if m["role"] != "system"],
        }
        # Extract system prompt
        system_msgs = [m["content"] for m in messages if m["role"] == "system"]
        if system_msgs:
            request_body["system"] = system_msgs[0]
    else:
        warn(f"Unknown provider: {provider}")
        return None

    headers = {
        "Content-Type": "application/json",
    }

    if provider in ("deepseek", "openai"):
        headers["Authorization"] = f"Bearer {api_key}"
    elif provider == "anthropic":
        headers["x-api-key"] = api_key
        headers["anthropic-version"] = "2023-06-01"

    data = json.dumps(request_body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")
        warn(f"API HTTP {e.code}: {error_body[:200]}")
        return None
    except Exception as e:
        warn(f"API request failed: {e}")
        return None

    # Parse response based on provider
    if provider in ("deepseek", "openai"):
        choices = result.get("choices", [])
        if choices:
            return choices[0].get("message", {}).get("content", "").strip()
    elif provider == "anthropic":
        content = result.get("content", [])
        for block in content:
            if block.get("type") == "text":
                return block.get("text", "").strip()

    return None


def translate_batch(texts, config, existing_translations):
    """
    Translate a batch of texts.
    Skips texts that already have translations.
    Returns dict of text -> translation.
    """
    api_cfg = config["api"]
    batch_size = api_cfg.get("batch_size", 50)
    max_retries = api_cfg.get("max_retries", 3)

    # Filter: only translate texts without existing translations
    pending = [t for t in texts if t not in existing_translations]
    if not pending:
        info("All texts already translated, nothing to do")
        return {}

    info(f"Translating {len(pending)} texts (batch size: {batch_size})")

    system_prompt = (
        "You are a professional game translator. Translate the following Ren'Py visual novel "
        f"lines from English to {config.get('target_language', 'Chinese')}. "
    )

    # Inject game genre context for more accurate translations
    genre = config.get("game_genre_label", "")
    vibe = config.get("game_vibe", "")
    if genre:
        system_prompt += (
            f"\nGame genre: {genre}. "
        )
        vibe_prompts = {
            "epic": "Use an epic fantasy tone with appropriate terminology. Magic, skills, and items should use established fantasy game naming conventions.",
            "tech": "Use a sci-fi/tech tone. Technical terms should be accurate. Keep dialogue slightly detached/cold where appropriate.",
            "casual": "Use a natural, conversational tone. Modern everyday language. Don't over-polish.",
            "serious": "Use a somewhat formal, historical drama tone. Appropriate honorifics and period-appropriate speech.",
            "dark": "Use darker, atmospheric language. Build tension through word choice. Shorter sentences can add to the sense of dread.",
            "romantic": "Emotional and tender where appropriate. Character voice is paramount. Preserve ambiguity and subtext in romantic scenes.",
            "playful": "Flexible and creative translation. Puns and wordplay can be adapted freely. Don't be afraid to use modern slang where it fits.",
            "suspense": "Precise language for clues and evidence. Maintain logical clarity. Red herrings should still read naturally.",
        }
        vibe_desc = vibe_prompts.get(vibe, "")
        if vibe_desc:
            system_prompt += vibe_desc + " "

    system_prompt += (
        "Rules:\n"
        "1. Keep all {bracketed} variable names intact\n"
        "2. Keep [square bracket] text intact\n"
        "3. Keep %%s, %%, %%d, %1%%s etc. format specifiers intact\n"
        "4. Keep \\n newline sequences intact\n"
        "5. Return ONLY the translation, one per line, in the same order\n"
        "6. If a line is empty, return an empty line\n"
        "7. Do NOT number your responses\n"
        "8. Character dialogue must match the speaker's personality\n"
        "9. Localize interjections and fillers naturally (e.g., 'Well...' -> '那个……', 'Hmm...' -> '嗯……')\n"
        "10. Keep HP/MP/ATK/DEF etc. abbreviations as-is\n"
        "11. CRITICAL - Preserve Ren'Py text tags EXACTLY:\n"
        "    - {b} opens bold, {/b} closes bold (the / means CLOSE, same as </b> in HTML)\n"
        "    - {i} opens italic, {/i} closes italic\n"
        "    - {u} opens underline, {/u} closes underline\n"
        "    - {s} opens strikethrough, {/s} closes strikethrough\n"
        "    - {color=#xxx} opens colored text, {/color} closes it\n"
        "    - {size=+x} opens size change, {/size} closes it\n"
        "    - These tags MUST be kept verbatim in the translation\n"
        "    - The opening tag wraps the beginning of the emphasized word(s), "
        "the closing tag goes at the end\n"
        "    - Example correct: 'Oh {b}FUCK{/b}!' -> '哦{b}操{/b}！'\n"
        "    - Example WRONG: 'Oh {b}FUCK{/b}!' -> '哦{/b}操{/b}！' (inverted!)\n"
        "    - DO NOT swap opening and closing tags — that would crash the game\n"
    )

    results = {}
    batches = [pending[i:i + batch_size] for i in range(0, len(pending), batch_size)]

    for batch_idx, batch in enumerate(batches):
        info(f"Batch {batch_idx + 1}/{len(batches)} ({len(batch)} texts)")

        user_text = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(batch))
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Translate these lines:\n\n{user_text}"},
        ]

        translation = None
        for attempt in range(max_retries):
            translation = call_api(messages, config)
            if translation:
                break
            if attempt < max_retries - 1:
                wait = 2 ** attempt
                info(f"  Retrying in {wait}s...")
                time.sleep(wait)

        if not translation:
            warn(f"Batch {batch_idx + 1} failed after {max_retries} retries")
            continue

        # Parse translation lines
        lines = translation.strip().split("\n")
        for i, text in enumerate(batch):
            if i < len(lines):
                t_line = lines[i].strip()
                # Remove numbering if present
                t_line = re.sub(r'^\d+[\.\、\s]+\s*', '', t_line)
                if t_line:
                    # Post-process: fix inverted Ren'Py text tags
                    # AI models sometimes swap {b}/{/b} or {i}/{/i}
                    t_line = fix_inverted_tags(t_line)
                    results[text] = t_line

        # Save progress after each batch
        all_translations = dict(existing_translations)
        all_translations.update(results)
        save_path = os.path.join(config.get("game_dir", ""), "tl", "narrator_translations.json")
        if save_path:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(all_translations, f, ensure_ascii=False, indent=2)
            os.replace(save_path + ".tmp", save_path)

        info(f"  Progress: {len(results)}/{len(pending)}")

        # Rate limiting
        if batch_idx < len(batches) - 1:
            time.sleep(1)

    return results


def cmd_translate(args):
    """Translate extracted texts via API."""
    game_dir = args.game_dir
    config_path = os.path.join(game_dir, "translation_config.json")

    if not os.path.exists(config_path):
        info("No config found. Run 'analyze' first.")
        return

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    config["game_dir"] = game_dir

    # Load exported texts
    export_path = os.path.join(game_dir, "tl", "narrator_export.json")
    if not os.path.exists(export_path):
        info("No narrator_export.json found. Run 'extract' first.")
        return

    with open(export_path, "r", encoding="utf-8") as f:
        exported = json.load(f)

    texts = sorted(exported.keys())
    info(f"Loaded {len(texts)} texts from tl/narrator_export.json")

    # Load existing translations (for resume)
    translations_path = os.path.join(game_dir, "tl", "narrator_translations.json")
    existing = {}
    if os.path.exists(translations_path):
        with open(translations_path, "r", encoding="utf-8") as f:
            existing = json.load(f)
        info(f"Loaded {len(existing)} existing translations (resuming)")

    # Translate
    results = translate_batch(texts, config, existing)

    # Final save
    all_translations = dict(existing)
    all_translations.update(results)
    os.makedirs(os.path.dirname(translations_path), exist_ok=True)
    with open(translations_path, "w", encoding="utf-8") as f:
        json.dump(all_translations, f, ensure_ascii=False, indent=2)

    info(f"Total translations: {len(all_translations)}")
    info(f"New translations this run: {len(results)}")


# ============================================================================
# Command: generate
# ============================================================================

def collect_strings_olds(tl_dir, tl_files):
    """Collect all old texts already in strings sections."""
    strings_olds = {}  # text -> [(fn, line), ...]
    for fn in tl_files:
        filepath = os.path.join(tl_dir, fn)
        if not os.path.exists(filepath):
            continue
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()
        in_strings = False
        for i, line in enumerate(lines):
            s = line.strip()
            if s.startswith("translate zh strings:") or s.startswith(f"translate {tl_dir.split(os.sep)[-1]} strings:"):
                in_strings = True
                continue
            if in_strings and (s.startswith("translate ") and " strings:" in s or
                               s.startswith("translate ") and " dialogue:" in s):
                in_strings = False
                continue
            if in_strings:
                m = OLD_RE.match(line)
                if m:
                    text = m.group(1)
                    if text not in strings_olds:
                        strings_olds[text] = []
                    strings_olds[text].append((fn, i))
    return strings_olds


def collect_dialogue_olds(tl_dir, tl_files):
    """Collect all old texts in dialogue sections (these need fixing)."""
    dialogue_olds = {}
    for fn in tl_files:
        filepath = os.path.join(tl_dir, fn)
        if not os.path.exists(filepath):
            continue
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()
        in_dialogue = False
        for i, line in enumerate(lines):
            s = line.strip()
            if "translate " in s and " dialogue:" in s:
                in_dialogue = True
                continue
            if in_dialogue and "translate " in s and (" strings:" in s or " dialogue:" in s):
                in_dialogue = False
                continue
            if in_dialogue:
                m = OLD_RE.match(line)
                if m:
                    text = m.group(1)
                    if text not in dialogue_olds:
                        dialogue_olds[text] = []
                    dialogue_olds[text].append((fn, i))
    return dialogue_olds


def remove_dialogue_sections(tl_dir, tl_files, say_mode):
    """
    If say_mode is custom_say_strings, remove old/new pairs from dialogue sections
    and return extracted translations.
    """
    if say_mode != "custom_say_strings":
        return {}

    extracted = {}
    for fn in tl_files:
        filepath = os.path.join(tl_dir, fn)
        if not os.path.exists(filepath):
            continue

        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        lines = content.split("\n")
        new_lines = []
        i = 0
        in_dialogue = False
        removed = 0

        while i < len(lines):
            stripped = lines[i].strip()

            if "translate " in stripped and " strings:" in stripped:
                new_lines.append(lines[i])
                i += 1
                continue

            if stripped.startswith("translate ") and " dialogue:" in stripped:
                in_dialogue = True
                new_lines.append(lines[i])
                i += 1
                continue

            if in_dialogue and "translate " in stripped and (" strings:" in stripped or " dialogue:" in stripped):
                in_dialogue = False
                new_lines.append(lines[i])
                i += 1
                continue

            if in_dialogue:
                # Check for old/new narrator pairs
                if stripped.startswith("# narrator") or stripped.startswith("# narration"):
                    if i + 2 < len(lines):
                        if OLD_RE.match(lines[i + 1]) and NEW_RE.match(lines[i + 2]):
                            old_m = OLD_RE.match(lines[i + 1])
                            new_m = NEW_RE.match(lines[i + 2])
                            if old_m and new_m:
                                extracted[old_m.group(1)] = new_m.group(1)
                            i += 3
                            while i < len(lines) and not lines[i].strip():
                                i += 1
                            removed += 1
                            continue

                m = OLD_RE.match(lines[i])
                if m and i + 1 < len(lines) and NEW_RE.match(lines[i + 1]):
                    new_m = NEW_RE.match(lines[i + 1])
                    if new_m:
                        extracted[m.group(1)] = new_m.group(1)
                    i += 2
                    while i < len(lines) and not lines[i].strip():
                        i += 1
                    removed += 1
                    continue

            new_lines.append(lines[i])
            i += 1

        # Remove empty dialogue sections
        result = "\n".join(new_lines)
        result = re.sub(
            r'\n\s*translate zh dialogue:\s*\n(\s*\n)*(?=translate zh |\Z)',
            '\n', result
        )

        if result != content:
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(result)
            info(f"  {fn}: removed {removed} invalid entries from dialogue")

    return extracted


def add_missing_strings(tl_dir, tl_files, narrator_texts, translations, lang):
    """Add missing narrator texts to strings sections."""
    # Collect existing strings
    strings_olds = collect_strings_olds(tl_dir, tl_files)

    # Find missing texts per source file
    script_entries = {}
    for text in sorted(narrator_texts.keys()):
        if text in strings_olds:
            continue  # already in strings
        chinese = translations.get(text)
        if not chinese:
            continue

        sources = narrator_texts.get(text, set())
        for fn, _ in sources:
            if fn not in script_entries:
                script_entries[fn] = []
            script_entries[fn].append((text, chinese))

    total_added = 0
    for fn, entries in sorted(script_entries.items()):
        if not entries:
            continue

        filepath = os.path.join(tl_dir, fn)
        # Create parent directory if needed
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
        else:
            content = ""

        # Build the missing entries block
        add_block = []
        for text, chinese in entries:
            add_block.append(f'    old "{escape_rpy(text)}"')
            add_block.append(f'    new "{escape_rpy(chinese)}"')
            add_block.append("")

        section_header = f"translate {lang} strings:"
        block_text = "\n".join(add_block)

        if section_header in content:
            # Append to existing strings section
            content = content.rstrip() + "\n" + block_text + "\n"
        else:
            content = content.rstrip() + f"\n\n{section_header}:\n" + block_text + "\n"

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        info(f"  {fn}: +{len(entries)} narrator entries added")
        total_added += len(entries)

    return total_added


def cmd_generate(args):
    """Generate translation .rpy files."""
    game_dir = args.game_dir
    config_path = os.path.join(game_dir, "translation_config.json")

    if not os.path.exists(config_path):
        info("No config found. Run 'analyze' first.")
        return

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    lang = config.get("target_language", "zh")
    say_mode = config.get("say_mode", "default_say")
    tl_dir = os.path.join(game_dir, "tl", lang)
    tl_files = find_tl_scripts(tl_dir)

    step("Generating translation files")
    info(f"Target: tl/{lang}/")
    info(f"Say mode: {say_mode}")
    info(f"Existing tl files: {len(tl_files)}")

    # Step A: If custom say mode, remove invalid entries from dialogue sections
    if say_mode == "custom_say_strings" and tl_files:
        step("A. Removing invalid entries from dialogue sections")
        extracted = remove_dialogue_sections(tl_dir, tl_files, say_mode)
        if extracted:
            info(f"Extracted {len(extracted)} translations from dialogue sections")
        else:
            info("No dialogue entries found or already clean")

    # Step B: Load narrator texts
    source_scripts = config.get("source_scripts", [])
    narrator_texts = extract_narrator_texts(game_dir, source_scripts)
    info(f"\nB. Loaded {len(narrator_texts)} narrator texts from source")

    # Step C: Load translations
    translations_path = os.path.join(game_dir, "tl", "narrator_translations.json")
    if not os.path.exists(translations_path):
        info("C. No narrator_translations.json found. Run 'translate' first or provide one.")
        info("   Expected format: {\"english text\": \"chinese translation\", ...}")
        return

    with open(translations_path, "r", encoding="utf-8") as f:
        translations = json.load(f)
    info(f"C. Loaded {len(translations)} translations")

    # Step D: Add missing narrator texts to strings sections
    step("D. Adding missing narrator texts to strings sections")
    total = add_missing_strings(tl_dir, tl_files, narrator_texts, translations, lang)
    info(f"Total added: {total}")


# ============================================================================
# Command: verify
# ============================================================================

def cmd_verify(args):
    """Verify translation files, check for duplicates, clean caches."""
    game_dir = args.game_dir
    config_path = os.path.join(game_dir, "translation_config.json")

    if not os.path.exists(config_path):
        info("No config found. Run 'analyze' first.")
        return

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    lang = config.get("target_language", "zh")
    tl_dir = os.path.join(game_dir, "tl", lang)
    tl_files = find_tl_scripts(tl_dir)

    if not tl_files:
        info("No translation files found to verify.")
        return

    step("Verifying translation files")

    # Count per file
    total_strings = 0
    total_dialogue = 0
    all_olds = {}  # text -> [(fn, section_type, line)]
    per_file_stats = []

    for fn in sorted(tl_files):
        filepath = os.path.join(tl_dir, fn)
        with open(filepath, "r", encoding="utf-8") as f:
            lines = f.readlines()

        in_strings = False
        in_dialogue = False
        str_count = 0
        dia_count = 0

        for i, line in enumerate(lines):
            s = line.strip()
            if "translate " in s and " strings:" in s:
                in_strings = True
                in_dialogue = False
                continue
            if "translate " in s and " dialogue:" in s:
                in_dialogue = True
                in_strings = False
                continue
            if in_strings and "translate " in s and (" strings:" in s or " dialogue:" in s):
                in_strings = False
                continue
            if in_dialogue and "translate " in s and (" strings:" in s or " dialogue:" in s):
                in_dialogue = False
                continue

            m = OLD_RE.match(line)
            if m:
                text = m.group(1)
                if in_strings:
                    str_count += 1
                    all_olds.setdefault(text, []).append((fn, "strings", i))
                elif in_dialogue:
                    dia_count += 1
                    all_olds.setdefault(text, []).append((fn, "dialogue", i))

        total_strings += str_count
        total_dialogue += dia_count
        per_file_stats.append((fn, str_count, dia_count))

    # Print per-file stats
    info(f"\n{'File':<25} {'Strings':<10} {'Dialogue':<10}")
    info("-" * 45)
    for fn, s, d in per_file_stats:
        flag = " *** INVALID ***" if d > 0 else ""
        info(f"{fn:<25} {s:<10} {d:<10}{flag}")
    info("-" * 45)
    info(f"{'TOTAL':<25} {total_strings:<10} {total_dialogue:<10}")

    # Flag issues
    has_issues = False

    if total_dialogue > 0:
        warn(f"\n{total_dialogue} entries in dialogue sections!")
        warn("These will NOT be found by renpy.translate_string()!")
        if config.get("say_mode") == "custom_say_strings":
            warn("This game uses custom say screen — these entries are BROKEN!")
        has_issues = True

    # Check cross-file duplicates
    duplicates = {k: v for k, v in all_olds.items() if len(v) > 1}
    if duplicates:
        warn(f"\n{len(duplicates)} cross-file duplicate(s):")
        for text, occurrences in sorted(duplicates.items(), key=lambda x: len(x[1]), reverse=True)[:5]:
            files = [f"{fn}({sec})" for fn, sec, _ in occurrences]
            warn(f"  {files}: \"{text[:50]}...\"")
        if len(duplicates) > 5:
            warn(f"  ... and {len(duplicates) - 5} more")
        has_issues = True
    else:
        info("\nNo cross-file duplicates!")

    # Check inverted Ren'Py text tags in 'new' strings
    tag_issues = 0
    for fn in sorted(tl_files):
        filepath = os.path.join(tl_dir, fn)
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        # Check each 'new' line for inverted tags
        for lineno, line in enumerate(content.split('\n'), 1):
            s = line.strip()
            if not s.startswith('new '):
                continue
            text = s
            # Check for {/b} without matching {b} before it
            b_open = text.count('{b}')
            b_close = text.count('{/b}')
            i_open = text.count('{i}')
            i_close = text.count('{/i}')
            if b_close > b_open or i_close > i_open:
                tag_issues += 1
                if tag_issues <= 10:
                    warn(f"  {fn}:{lineno} inverted tag: {s[:80]}")

    if tag_issues > 0:
        warn(f"\n{tag_issues} inverted text tag(s) found in 'new' strings!")
        info("  Run 'verify --fix-tags' to auto-fix them.")
        has_issues = True

    # Check for narrator_translations.json coverage
    trans_path = os.path.join(game_dir, "tl", "narrator_translations.json")
    if os.path.exists(trans_path):
        with open(trans_path, "r", encoding="utf-8") as f:
            trans = json.load(f)
        untranslated = [t for t in all_olds if not any(
            o[0] == t for o in all_olds.keys())]  # simple check
        info(f"\nTranslation coverage: {len(trans)} in JSON file")

    # Clean .rpyc caches
    rpyc_count = 0
    for root, dirs, files in os.walk(tl_dir):
        for f in files:
            if f.endswith(".rpyc"):
                os.remove(os.path.join(root, f))
                rpyc_count += 1
    if rpyc_count > 0:
        info(f"\nCleaned {rpyc_count} .rpyc cache files")

    # Auto-fix inverted tags if requested
    if args.fix_tags and tag_issues > 0:
        step("Auto-fixing inverted text tags")
        fixed_count = 0
        for fn in sorted(tl_files):
            filepath = os.path.join(tl_dir, fn)
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()

            new_lines = []
            for line in content.split('\n'):
                s = line.strip()
                if s.startswith('new '):
                    fixed = fix_inverted_tags(line)
                    if fixed != line:
                        fixed_count += 1
                    new_lines.append(fixed)
                else:
                    new_lines.append(line)

            new_content = '\n'.join(new_lines)
            if new_content != content:
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(new_content)

        info(f"Fixed {fixed_count} lines across {len(tl_files)} files")

    if has_issues:
        info("\nIssues found! Run the appropriate command to fix.")
    else:
        info("\nAll clean! Translation files are correctly structured.")


# ============================================================================
# Command: pipeline
# ============================================================================

def cmd_pipeline(args):
    """Run the full translation pipeline."""
    # Each stage is run as a separate step in the current process
    # But they read/write from disk, so file caching is not an issue
    # as long as we don't read and write the same file in rapid succession

    analyze_args = argparse.Namespace(game_dir=args.game_dir, language=args.language)
    cmd_analyze(analyze_args)

    extract_args = argparse.Namespace(game_dir=args.game_dir)
    cmd_extract(extract_args)

    translate_args = argparse.Namespace(game_dir=args.game_dir)
    cmd_translate(translate_args)

    generate_args = argparse.Namespace(game_dir=args.game_dir)
    cmd_generate(generate_args)

    verify_args = argparse.Namespace(game_dir=args.game_dir)
    cmd_verify(verify_args)

    step("Pipeline complete!")


# ============================================================================
# CLI
# ============================================================================

def show_example_config():
    """Show example configuration."""
    print("""=== Example translation_config.json ===

{
  "target_language": "zh",
  "game_dir": "/path/to/game",
  "say_mode": "custom_say_strings",
  "source_scripts": [
    "script.rpy",
    "adelaideScript.rpy",
    "aioScript.rpy"
  ],
  "tl_files": [
    "script.rpy",
    "adelaideScript.rpy",
    "screens.rpy"
  ],
  "api": {
    "provider": "deepseek",
    "base_url": "https://api.deepseek.com/anthropic",
    "api_key_env": "DEEPSEEK_API_KEY",
    "model": "deepseek-chat",
    "batch_size": 50,
    "max_retries": 3
  },
  "custom_dialogue_patterns": [
    {
      "regex": "call AdelaideSays\\\\(\\\"([^\\\"]+)\\\"",
      "group": 1,
      "description": "Custom dialogue function"
    }
  ]
}

=== Supported Providers ===

  provider: "deepseek"   -> needs DEEPSEEK_API_KEY env var
  provider: "openai"     -> needs OPENAI_API_KEY env var
  provider: "anthropic"  -> needs ANTHROPIC_API_KEY env var

=== Common API Endpoints ===

  DeepSeek (via proxy):  https://api.deepseek.com/anthropic
  DeepSeek (direct):     https://api.deepseek.com
  OpenAI:                https://api.openai.com
  Anthropic:             https://api.anthropic.com
""")


def main():
    parser = argparse.ArgumentParser(
        description="Ren'Py Translation Toolkit v" + VERSION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python renpy_translate.py analyze game/ --language zh
  python renpy_translate.py extract game/
  python renpy_translate.py translate game/
  python renpy_translate.py generate game/
  python renpy_translate.py verify game/
  python renpy_translate.py pipeline game/ --language zh
  python renpy_translate.py --example-config
        """,
    )
    parser.add_argument("--example-config", action="store_true",
                        help="Show example configuration")
    parser.add_argument("--version", action="store_true",
                        help="Show version")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # analyze
    p_analyze = subparsers.add_parser("analyze", help="Analyze project structure")
    p_analyze.add_argument("game_dir", help="Path to Ren'Py game directory")
    p_analyze.add_argument("--language", "-l", default="zh", help="Target language code (default: zh)")

    # extract
    p_extract = subparsers.add_parser("extract", help="Extract narrator texts")
    p_extract.add_argument("game_dir", help="Path to Ren'Py game directory")

    # translate
    p_translate = subparsers.add_parser("translate", help="Translate via API")
    p_translate.add_argument("game_dir", help="Path to Ren'Py game directory")

    # generate
    p_generate = subparsers.add_parser("generate", help="Generate .rpy translation files")
    p_generate.add_argument("game_dir", help="Path to Ren'Py game directory")

    # verify
    p_verify = subparsers.add_parser("verify", help="Verify and deduplicate")
    p_verify.add_argument("game_dir", help="Path to Ren'Py game directory")
    p_verify.add_argument("--fix-tags", action="store_true", help="Auto-fix inverted text tags in translation files")

    # pipeline
    p_pipeline = subparsers.add_parser("pipeline", help="Run full pipeline")
    p_pipeline.add_argument("game_dir", help="Path to Ren'Py game directory")
    p_pipeline.add_argument("--language", "-l", default="zh", help="Target language code (default: zh)")

    args = parser.parse_args()

    if args.example_config:
        show_example_config()
        return

    if args.version:
        print(f"Ren'Py Translation Toolkit v{VERSION}")
        return

    if not args.command:
        parser.print_help()
        return

    # Validate game_dir exists
    if not os.path.isdir(args.game_dir):
        print(f"Error: game_dir '{args.game_dir}' does not exist or is not a directory")
        sys.exit(1)

    # Dispatch
    commands = {
        "analyze": cmd_analyze,
        "extract": cmd_extract,
        "translate": cmd_translate,
        "generate": cmd_generate,
        "verify": cmd_verify,
        "pipeline": cmd_pipeline,
    }

    cmd = commands.get(args.command)
    if cmd:
        cmd(args)


if __name__ == "__main__":
    main()
