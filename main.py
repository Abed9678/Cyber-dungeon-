import pygame
import random
import math
import json
from dataclasses import dataclass

pygame.init()

WIDTH, HEIGHT = 1100, 700
FPS = 60
TILE = 48
MAP_W, MAP_H = 42, 30
SAVE_FILE = "cyber_save.json"

# Colors
BG = (12, 14, 22)
FLOOR = (34, 38, 55)
WALL = (80, 88, 115)
GRID = (45, 49, 68)
PLAYER = (70, 210, 255)
ENEMY = (255, 85, 110)
BOSS = (180, 80, 255)
BULLET = (255, 235, 120)
ORB = (90, 255, 160)
DOOR = (255, 180, 80)
TEXT = (235, 240, 255)
DARK = (0, 0, 0)

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Cyber Dungeon: Neon Survival")
clock = pygame.time.Clock()
font = pygame.font.SysFont("arial", 22)
big_font = pygame.font.SysFont("arial", 52, bold=True)
small_font = pygame.font.SysFont("arial", 16)

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])

def draw_text(surf, text, x, y, color=TEXT, fnt=font):
    surf.blit(fnt.render(str(text), True, color), (x, y))

@dataclass
class Upgrade:
    name: str
    desc: str
    key: str

UPGRADES = [
    Upgrade("Rapid Fire", "-20% shooting cooldown", "fire_rate"),
    Upgrade("Heavy Bullets", "+4 bullet damage", "damage"),
    Upgrade("Swift Boots", "+0.6 movement speed", "speed"),
    Upgrade("Max Shield", "+20 max health", "max_hp"),
    Upgrade("Armor Plating", "Reduce incoming damage by 10%", "resist"),
    Upgrade("Piercing Rounds", "Bullets pass through 1 more enemy", "pierce"),
    Upgrade("Magnet Chip", "Collect XP from farther away", "magnet"),
]

CLASS_OPTIONS = [
    ("Sharpshooter", "High damage, fast shooting"),
    ("Tank", "More health to survive enemy hits"),
    ("Scout", "Faster movement and better pickup range"),
]

CLASS_UPGRADES = {
    "Sharpshooter": [
        Upgrade("Deadeye", "+6 bullet damage", "damage"),
        Upgrade("Piercing Focus", "+1 bullet pierce", "pierce"),
        Upgrade("Quickshot", "-0.05 shooting cooldown", "fire_rate"),
    ],
    "Tank": [
        Upgrade("Heavy Armor", "+30 max health", "max_hp"),
        Upgrade("Brute Force", "+4 bullet damage", "damage"),
        Upgrade("Enduring Frame", "+35 movement speed", "speed"),
    ],
    "Scout": [
        Upgrade("Sprint Boots", "+45 movement speed", "speed"),
        Upgrade("Data Magnet", "+45 magnet range", "magnet"),
        Upgrade("Reflex Trigger", "-0.05 shooting cooldown", "fire_rate"),
    ],
}

SKINS = [
    {"name": "Default", "cost": 0, "color": PLAYER, "accent": (230, 255, 255)},
    {"name": "Neon Edge", "cost": 24, "color": (120, 255, 255), "accent": (255, 80, 220)},
    {"name": "Flame Runner", "cost": 38, "color": (255, 145, 60), "accent": (255, 220, 120)},
    {"name": "Toxic Pulse", "cost": 54, "color": (120, 255, 150), "accent": (80, 240, 130)},
]

class Camera:
    def __init__(self):
        self.x = 0
        self.y = 0

    def follow(self, target):
        self.x = target.x - WIDTH // 2
        self.y = target.y - HEIGHT // 2
        self.x = clamp(self.x, 0, MAP_W * TILE - WIDTH)
        self.y = clamp(self.y, 0, MAP_H * TILE - HEIGHT)

    def apply(self, x, y):
        return int(x - self.x), int(y - self.y)

class Particle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.vx = random.uniform(-170, 170)
        self.vy = random.uniform(-170, 170)
        self.life = random.uniform(0.25, 0.55)
        self.color = color
        self.size = random.randint(2, 5)

    def update(self, dt):
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, cam):
        if self.life <= 0:
            return
        x, y = cam.apply(self.x, self.y)
        pygame.draw.circle(screen, self.color, (x, y), self.size)

class Bullet:
    def __init__(self, x, y, tx, ty, damage, pierce):
        self.x = x
        self.y = y
        angle = math.atan2(ty - y, tx - x)
        self.vx = math.cos(angle) * 620
        self.vy = math.sin(angle) * 620
        self.life = 1.0
        self.damage = damage
        self.pierce = pierce

    def update(self, dt, game):
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt

        if game.is_wall_pixel(self.x, self.y):
            self.life = 0
            return

        for enemy in game.enemies:
            if enemy.hp > 0 and dist((self.x, self.y), (enemy.x, enemy.y)) < enemy.radius + 5:
                enemy.hp -= self.damage
                self.pierce -= 1
                for _ in range(6):
                    game.particles.append(Particle(self.x, self.y, ENEMY if not enemy.is_boss else BOSS))
                if self.pierce < 0:
                    self.life = 0
                break

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        pygame.draw.circle(screen, BULLET, (x, y), 5)

class RangedBullet:
    def __init__(self, x, y, tx, ty):
        self.x = x
        self.y = y
        angle = math.atan2(ty - y, tx - x)
        self.vx = math.cos(angle) * 380
        self.vy = math.sin(angle) * 380
        self.life = 2.0
        self.damage = 18
        self.radius = 6

    def update(self, dt, game):
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt

        if game.is_wall_pixel(self.x, self.y):
            self.life = 0
            return

        if dist((self.x, self.y), (game.player.x, game.player.y)) < self.radius + game.player.radius:
            game.player.take_damage(self.damage)
            self.life = 0
            for _ in range(8):
                game.particles.append(Particle(self.x, self.y, ENEMY))

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        pygame.draw.circle(screen, (255, 160, 80), (x, y), self.radius)

class XPOrb:
    def __init__(self, x, y, value=1):
        self.x = x
        self.y = y
        self.value = value

    def update(self, dt, player):
        d = dist((self.x, self.y), (player.x, player.y))
        if d < player.magnet:
            if d > 0:
                self.x += (player.x - self.x) / d * 280 * dt
                self.y += (player.y - self.y) / d * 280 * dt

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        pygame.draw.circle(screen, ORB, (x, y), 6)
        pygame.draw.circle(screen, (220, 255, 235), (x, y), 2)

class PointItem:
    def __init__(self, x, y, value=10):
        self.x = x
        self.y = y
        self.value = value

    def update(self, dt, player):
        if dist((self.x, self.y), (player.x, player.y)) < player.radius + 10:
            player.score += self.value
            return True
        return False

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        pygame.draw.circle(screen, (255, 240, 120), (x, y), 8)
        pygame.draw.circle(screen, (255, 255, 180), (x, y), 4)

class HealthBoost:
    def __init__(self, x, y, heal=26):
        self.x = x
        self.y = y
        self.heal = heal
        self.radius = 10

    def update(self, dt, player):
        if dist((self.x, self.y), (player.x, player.y)) < player.radius + self.radius:
            player.hp = min(player.max_hp, player.hp + self.heal)
            return True
        return False

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        pygame.draw.circle(screen, (140, 255, 160), (x, y), self.radius)
        pygame.draw.line(screen, (255, 255, 255), (x - 4, y), (x + 4, y), 3)
        pygame.draw.line(screen, (255, 255, 255), (x, y - 4), (x, y + 4), 3)

class Hazard:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.size = 26
        self.damage = 14
        self.cooldown = 0
        angle = random.uniform(0, math.tau)
        self.vx = math.cos(angle) * 60
        self.vy = math.sin(angle) * 60

    def update(self, dt, game):
        self.cooldown = max(0, self.cooldown - dt)
        next_x = self.x + self.vx * dt
        next_y = self.y + self.vy * dt
        if game.is_wall_pixel(next_x, self.y):
            self.vx *= -1
        else:
            self.x = next_x
        if game.is_wall_pixel(self.x, next_y):
            self.vy *= -1
        else:
            self.y = next_y

        if dist((self.x, self.y), (game.player.x, game.player.y)) < self.size // 2 + game.player.radius:
            if self.cooldown <= 0:
                game.player.take_damage(self.damage)
                self.cooldown = 0.9

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        rect = pygame.Rect(x - self.size // 2, y - self.size // 2, self.size, self.size)
        pygame.draw.rect(screen, (180, 60, 70), rect, border_radius=8)
        pygame.draw.line(screen, (255, 160, 160), (x - 8, y), (x + 8, y), 3)
        pygame.draw.line(screen, (255, 160, 160), (x, y - 8), (x, y + 8), 3)

class Enemy:
    def __init__(self, x, y, wave, boss=False, etype="normal"):
        self.x = x
        self.y = y
        self.is_boss = boss
        self.etype = etype
        self.radius = 15 if not boss else 34
        self.max_hp = 20 + wave * 5 if not boss else 250 + wave * 35
        self.hp = self.max_hp
        self.speed = random.uniform(75, 115) + wave * 2 if not boss else 65
        self.damage = 10 if not boss else 22
        self.hit_cd = 0
        self.shoot_timer = 0
        self.path_timer = 0
        self.wander = random.random() * math.tau

        if self.etype == "fast":
            self.speed *= 1.45
            self.max_hp = max(10, self.max_hp - 10)
            self.hp = self.max_hp
            self.damage = max(6, self.damage - 2)
            self.radius = 12
        elif self.etype == "ranged":
            self.speed *= 0.76
            self.max_hp += 8
            self.hp = self.max_hp
            self.damage = 0
            self.shoot_timer = random.uniform(0.6, 1.2)
        elif self.etype == "tank":
            self.speed *= 0.7
            self.max_hp += 28
            self.hp = self.max_hp
            self.damage += 4
            self.radius = 18
        elif self.etype == "exploder":
            self.speed *= 0.82
            self.max_hp += 14
            self.hp = self.max_hp
            self.damage = 16
            self.radius = 18

    def update(self, dt, game):
        self.hit_cd -= dt
        self.shoot_timer = max(0, self.shoot_timer - dt)
        px, py = game.player.x, game.player.y
        d = dist((self.x, self.y), (px, py))

        if self.etype == "ranged":
            if d > 240:
                dx, dy = px - self.x, py - self.y
                if d > 0:
                    nx, ny = dx / d, dy / d
                    self.try_move(nx * self.speed * dt, ny * self.speed * dt, game)
            elif d < 160:
                dx, dy = self.x - px, self.y - py
                if d > 0:
                    nx, ny = dx / d, dy / d
                    self.try_move(nx * self.speed * dt, ny * self.speed * dt, game)
            if self.shoot_timer <= 0 and d < 420:
                self.shoot_timer = 2.2
                game.enemy_bullets.append(RangedBullet(self.x, self.y, px, py))
        else:
            if d < 520:
                dx, dy = px - self.x, py - self.y
                if d > 0:
                    nx, ny = dx / d, dy / d
                    self.try_move(nx * self.speed * dt, ny * self.speed * dt, game)
            else:
                self.wander += random.uniform(-1.5, 1.5) * dt
                self.try_move(math.cos(self.wander) * self.speed * 0.35 * dt,
                              math.sin(self.wander) * self.speed * 0.35 * dt, game)

        if d < self.radius + game.player.radius and self.hit_cd <= 0:
            game.player.take_damage(self.damage)
            self.hit_cd = 0.65
            for _ in range(15):
                game.particles.append(Particle(game.player.x, game.player.y, PLAYER))

    def try_move(self, dx, dy, game):
        if not game.is_wall_pixel(self.x + dx, self.y):
            self.x += dx
        if not game.is_wall_pixel(self.x, self.y + dy):
            self.y += dy

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        color = BOSS if self.is_boss else ( (90, 215, 255) if self.etype == "fast" else (230, 140, 230) if self.etype == "ranged" else ENEMY)
        pygame.draw.circle(screen, color, (x, y), self.radius)
        pygame.draw.circle(screen, (255, 210, 220), (x, y), max(2, self.radius // 3))
        bar_w = self.radius * 2
        pygame.draw.rect(screen, (50, 20, 30), (x - bar_w//2, y - self.radius - 13, bar_w, 5))
        pygame.draw.rect(screen, (255, 80, 90), (x - bar_w//2, y - self.radius - 13, int(bar_w * self.hp / self.max_hp), 5))

class Player:
    def __init__(self, x, y, class_type="Sharpshooter", skin_index=0):
        self.x = x
        self.y = y
        self.radius = 16
        self.class_type = class_type
        self.max_hp = 100
        self.hp = 100
        self.speed = 240
        self.damage = 14
        self.fire_cd = 0.22
        self.fire_timer = 0
        self.pierce = 0
        self.magnet = 95
        self.damage_resist = 0.0
        self.dash_cooldown = 0
        self.dash_timer = 0
        self.level = 1
        self.xp = 0
        self.xp_needed = 8
        self.score = 0
        self.coins = 0
        self.coin_score_threshold = 50
        self.skin_index = skin_index
        self.unlocked_skins = [0]

        if class_type == "Sharpshooter":
            self.damage += 4
            self.fire_cd = 0.18
            self.speed += 10
        elif class_type == "Tank":
            self.max_hp += 40
            self.hp += 40
            self.speed -= 30
            self.damage += 2
            self.damage_resist = 0.12
        elif class_type == "Scout":
            self.speed += 45
            self.magnet += 45
            self.fire_cd = 0.20
            self.damage_resist = 0.05

    def update(self, dt, game):
        keys = pygame.key.get_pressed()
        dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        mag = math.hypot(dx, dy)

        if self.dash_cooldown > 0:
            self.dash_cooldown = max(0, self.dash_cooldown - dt)

        if keys[pygame.K_SPACE] and self.dash_cooldown <= 0 and mag > 0 and not game.upgrade_menu:
            self.dash_timer = 0.16
            self.dash_cooldown = 2.2
            for _ in range(10):
                game.particles.append(Particle(self.x, self.y, (120, 255, 255)))

        speed = self.speed
        if self.dash_timer > 0:
            speed = self.speed * 3.3
            self.dash_timer -= dt
            for _ in range(3):
                game.particles.append(Particle(self.x + random.uniform(-10, 10), self.y + random.uniform(-10, 10), (120, 255, 255)))

        if mag:
            dx, dy = dx / mag, dy / mag
            self.try_move(dx * speed * dt, dy * speed * dt, game)

        self.fire_timer -= dt
        if pygame.mouse.get_pressed()[0] and self.fire_timer <= 0 and not game.upgrade_menu:
            mx, my = pygame.mouse.get_pos()
            wx, wy = mx + game.camera.x, my + game.camera.y
            game.bullets.append(Bullet(self.x, self.y, wx, wy, self.damage, self.pierce))
            self.fire_timer = self.fire_cd

    def try_move(self, dx, dy, game):
        if not game.is_wall_pixel(self.x + dx, self.y):
            self.x += dx
        if not game.is_wall_pixel(self.x, self.y + dy):
            self.y += dy

    def gain_xp(self, amount):
        self.xp += amount
        if self.xp >= self.xp_needed:
            self.xp -= self.xp_needed
            self.level += 1
            self.xp_needed = int(self.xp_needed * 1.35 + 4)
            return True
        return False

    def refresh_coin_threshold(self):
        self.coin_score_threshold = ((self.score // 50) + 1) * 50

    def add_score(self, amount):
        self.score += amount
        while self.score >= self.coin_score_threshold:
            self.coins += 1
            self.coin_score_threshold += 50

    def equip_skin(self, index):
        if index in self.unlocked_skins and 0 <= index < len(SKINS):
            self.skin_index = index

    def take_damage(self, amount):
        damage = max(1, int(amount * (1.0 - self.damage_resist)))
        self.hp -= damage
        return damage

    def draw(self, cam):
        x, y = cam.apply(self.x, self.y)
        skin = SKINS[self.skin_index] if 0 <= self.skin_index < len(SKINS) else SKINS[0]
        glow_radius = self.radius + 8
        pygame.draw.circle(screen, skin["accent"], (x, y), glow_radius, 2)
        pygame.draw.circle(screen, skin["color"], (x, y), self.radius)
        pygame.draw.circle(screen, skin["accent"], (x + 5, y - 4), 5)

        mx, my = pygame.mouse.get_pos()
        angle = math.atan2(my - y, mx - x)
        gun_end = (x + math.cos(angle) * 26, y + math.sin(angle) * 26)
        pygame.draw.line(screen, skin["accent"], (x, y), gun_end, 5)

        for i in range(3):
            rad = self.radius + 4 + i * 4
            color = skin["accent"] if i % 2 == 0 else (255, 255, 255)
            pygame.draw.circle(screen, color, (x, y), rad, 1)

        if self.dash_timer > 0:
            pygame.draw.circle(screen, (255, 220, 100), (x, y), self.radius + 12, 2)
            pygame.draw.line(screen, (255, 255, 255), (x - 10, y), (x + 10, y), 2)
            pygame.draw.line(screen, (255, 255, 255), (x, y - 10), (x, y + 10), 2)

class Game:
    def __init__(self):
        self.camera = Camera()
        self.state = "menu"
        self.selected_class = 0
        self.selected_skin = 0
        self.message_timer = 0
        self.new_game()

    def new_game(self):
        self.grid = self.generate_map()
        sx, sy = self.find_floor_center()
        self.player = Player(sx, sy, CLASS_OPTIONS[self.selected_class][0], self.selected_skin)
        self.enemies = []
        self.bullets = []
        self.enemy_bullets = []
        self.orbs = []
        self.particles = []
        self.hazards = []
        self.point_items = []
        self.health_boosts = []
        self.wave = 1
        self.wave_timer = 2
        self.upgrade_menu = False
        self.upgrade_choices = []
        self.message = "Survive. Shoot with mouse. Move with WASD."
        self.message_timer = 4
        self.spawn_hazards()
        self.spawn_point_items()
        self.spawn_health_boosts()
        self.spawn_wave()

    def generate_map(self):
        grid = [[1 for _ in range(MAP_W)] for _ in range(MAP_H)]
        rooms = []
        for _ in range(12):
            w, h = random.randint(5, 10), random.randint(4, 8)
            x, y = random.randint(1, MAP_W - w - 2), random.randint(1, MAP_H - h - 2)
            rooms.append((x, y, w, h))
            for yy in range(y, y + h):
                for xx in range(x, x + w):
                    grid[yy][xx] = 0

        for i in range(1, len(rooms)):
            x1, y1 = rooms[i-1][0] + rooms[i-1][2]//2, rooms[i-1][1] + rooms[i-1][3]//2
            x2, y2 = rooms[i][0] + rooms[i][2]//2, rooms[i][1] + rooms[i][3]//2
            for x in range(min(x1, x2), max(x1, x2)+1):
                grid[y1][x] = 0
            for y in range(min(y1, y2), max(y1, y2)+1):
                grid[y][x2] = 0
        return grid

    def find_floor_center(self):
        for y in range(MAP_H):
            for x in range(MAP_W):
                if self.grid[y][x] == 0:
                    return x * TILE + TILE//2, y * TILE + TILE//2
        return 100, 100

    def random_floor_pos(self, far_from_player=True):
        for _ in range(1000):
            x = random.randint(1, MAP_W - 2)
            y = random.randint(1, MAP_H - 2)
            if self.grid[y][x] == 0:
                px, py = x*TILE + TILE//2, y*TILE + TILE//2
                if not far_from_player or dist((px, py), (self.player.x, self.player.y)) > 450:
                    return px, py
        return self.find_floor_center()

    def spawn_hazards(self):
        self.hazards = []
        for _ in range(8):
            x, y = self.random_floor_pos()
            self.hazards.append(Hazard(x, y))

    def spawn_point_items(self):
        self.point_items = []
        for _ in range(5):
            x, y = self.random_floor_pos()
            self.point_items.append(PointItem(x, y, value=random.choice([8, 10, 12, 14])))

    def spawn_health_boosts(self):
        self.health_boosts = []
        for _ in range(3):
            x, y = self.random_floor_pos()
            self.health_boosts.append(HealthBoost(x, y, heal=random.choice([18, 22, 26])))

    def is_wall_pixel(self, x, y):
        gx, gy = int(x // TILE), int(y // TILE)
        if gx < 0 or gy < 0 or gx >= MAP_W or gy >= MAP_H:
            return True
        return self.grid[gy][gx] == 1

    def spawn_wave(self):
        count = 6 + self.wave * 2
        boss = self.wave % 5 == 0
        for _ in range(count):
            x, y = self.random_floor_pos()
            r = random.random()
            if r < 0.10:
                etype = "exploder"
            elif r < 0.24:
                etype = "ranged"
            elif r < 0.48:
                etype = "fast"
            elif r < 0.62:
                etype = "tank"
            else:
                etype = "normal"
            self.enemies.append(Enemy(x, y, self.wave, etype=etype))
        if boss:
            x, y = self.random_floor_pos()
            self.enemies.append(Enemy(x, y, self.wave, boss=True))
            self.set_message("BOSS WAVE!")
        else:
            self.set_message(f"Wave {self.wave}")

        if random.random() < 0.45:
            x, y = self.random_floor_pos()
            self.health_boosts.append(HealthBoost(x, y, heal=random.choice([18, 22, 26])))

    def update(self, dt):
        if self.state != "playing" or self.upgrade_menu:
            return

        self.player.update(dt, self)
        self.camera.follow(self.player)

        for bullet in self.bullets[:]:
            bullet.update(dt, self)
            if bullet.life <= 0:
                self.bullets.remove(bullet)

        for enemy in self.enemies[:]:
            enemy.update(dt, self)
            if enemy.hp <= 0:
                self.enemies.remove(enemy)
                self.player.add_score(10 if not enemy.is_boss else 100)
                for _ in range(2 if not enemy.is_boss else 14):
                    self.orbs.append(XPOrb(enemy.x + random.randint(-15, 15), enemy.y + random.randint(-15, 15), 1 if not enemy.is_boss else 2))
                for _ in range(18):
                    self.particles.append(Particle(enemy.x, enemy.y, BOSS if enemy.is_boss else ENEMY))
                if enemy.etype == "exploder":
                    if dist((enemy.x, enemy.y), (self.player.x, self.player.y)) < 120:
                        self.player.take_damage(28)
                    for _ in range(16):
                        self.particles.append(Particle(enemy.x, enemy.y, (255, 150, 100)))

        for orb in self.orbs[:]:
            orb.update(dt, self.player)
            if dist((orb.x, orb.y), (self.player.x, self.player.y)) < 24:
                self.orbs.remove(orb)
                if self.player.gain_xp(orb.value):
                    self.open_upgrade_menu()

        for item in self.point_items[:]:
            if item.update(dt, self.player):
                self.point_items.remove(item)
                self.player.add_score(item.value)
                for _ in range(10):
                    self.particles.append(Particle(item.x, item.y, ORB))

        for boost in self.health_boosts[:]:
            if boost.update(dt, self.player):
                self.health_boosts.remove(boost)
                for _ in range(12):
                    self.particles.append(Particle(boost.x, boost.y, (140, 255, 160)))

        for hazard in self.hazards:
            hazard.update(dt, self)

        for bullet in self.enemy_bullets[:]:
            bullet.update(dt, self)
            if bullet.life <= 0:
                self.enemy_bullets.remove(bullet)

        for p in self.particles[:]:
            p.update(dt)
            if p.life <= 0:
                self.particles.remove(p)

        if self.message_timer > 0:
            self.message_timer -= dt
            if self.message_timer <= 0:
                self.message = ""

        if not self.enemies:
            self.wave_timer -= dt
            if self.wave_timer <= 0:
                self.wave += 1
                self.wave_timer = 2
                self.spawn_wave()

        if self.player.hp <= 0:
            self.state = "gameover"

    def open_upgrade_menu(self):
        self.upgrade_menu = True
        choices = list(UPGRADES)
        choices += CLASS_UPGRADES.get(self.player.class_type, [])
        self.upgrade_choices = random.sample(choices, 3)
        self.set_message("Choose your upgrade.")

    def apply_upgrade(self, index):
        up = self.upgrade_choices[index]
        if up.key == "fire_rate":
            self.player.fire_cd = max(0.07, self.player.fire_cd * 0.8)
        elif up.key == "damage":
            self.player.damage += 4
        elif up.key == "speed":
            self.player.speed += 35
        elif up.key == "max_hp":
            self.player.max_hp += 20
            self.player.hp = min(self.player.max_hp, self.player.hp + 20)
        elif up.key == "pierce":
            self.player.pierce += 1
        elif up.key == "magnet":
            self.player.magnet += 55
        self.upgrade_menu = False

    def save(self):
        data = {
            "wave": self.wave,
            "score": self.player.score,
            "coins": self.player.coins,
            "skin_index": self.player.skin_index,
            "unlocked_skins": self.player.unlocked_skins,
            "coin_score_threshold": self.player.coin_score_threshold,
            "level": self.player.level,
            "hp": self.player.hp,
            "max_hp": self.player.max_hp,
            "damage": self.player.damage,
            "speed": self.player.speed,
            "fire_cd": self.player.fire_cd,
            "pierce": self.player.pierce,
            "magnet": self.player.magnet,
        }
        with open(SAVE_FILE, "w") as f:
            json.dump(data, f)

    def load(self):
        try:
            with open(SAVE_FILE) as f:
                data = json.load(f)
            self.new_game()
            self.wave = data.get("wave", 1)
            self.player.score = data.get("score", 0)
            self.player.coins = data.get("coins", 0)
            self.player.skin_index = data.get("skin_index", 0)
            self.player.unlocked_skins = data.get("unlocked_skins", [0])
            self.player.coin_score_threshold = data.get("coin_score_threshold", 50)
            self.player.level = data.get("level", 1)
            self.player.hp = data.get("hp", 100)
            self.player.max_hp = data.get("max_hp", 100)
            self.player.damage = data.get("damage", 14)
            self.player.speed = data.get("speed", 240)
            self.player.fire_cd = data.get("fire_cd", 0.22)
            self.player.pierce = data.get("pierce", 0)
            self.player.magnet = data.get("magnet", 95)
            self.player.refresh_coin_threshold()
            if self.player.skin_index not in self.player.unlocked_skins:
                self.player.skin_index = 0
            self.selected_skin = self.player.skin_index
            self.message = "Loaded save."
            self.state = "playing"
        except Exception:
            self.message = "No save file found."

    def draw_map(self):
        start_x = int(self.camera.x // TILE)
        start_y = int(self.camera.y // TILE)
        end_x = min(MAP_W, start_x + WIDTH // TILE + 3)
        end_y = min(MAP_H, start_y + HEIGHT // TILE + 3)

        for y in range(start_y, end_y):
            for x in range(start_x, end_x):
                rect = pygame.Rect(x*TILE - self.camera.x, y*TILE - self.camera.y, TILE, TILE)
                pygame.draw.rect(screen, WALL if self.grid[y][x] else FLOOR, rect)
                pygame.draw.rect(screen, GRID, rect, 1)

    def set_message(self, text, duration=3.5):
        self.message = text
        self.message_timer = duration

    def draw_hud(self):
        pygame.draw.rect(screen, (10, 12, 20), (0, 0, WIDTH, 58))
        hp_w = 260
        pygame.draw.rect(screen, (60, 18, 25), (20, 16, hp_w, 18))
        pygame.draw.rect(screen, (255, 70, 95), (20, 16, int(hp_w * self.player.hp / self.player.max_hp), 18))
        draw_text(screen, f"HP {int(self.player.hp)}/{self.player.max_hp}", 25, 13, TEXT, small_font)

        xp_w = 230
        pygame.draw.rect(screen, (20, 45, 40), (310, 16, xp_w, 18))
        pygame.draw.rect(screen, ORB, (310, 16, int(xp_w * self.player.xp / self.player.xp_needed), 18))
        draw_text(screen, f"Level {self.player.level} XP {self.player.xp}/{self.player.xp_needed}", 315, 13, TEXT, small_font)

        draw_text(screen, f"Wave: {self.wave}", 580, 14)
        draw_text(screen, f"Enemies: {len(self.enemies)}", 680, 14)
        if not self.enemies and self.wave_timer > 0:
            draw_text(screen, f"Next wave in {self.wave_timer:.1f}s", 780, 14, (190, 230, 255), small_font)
        dash_text = "Dash Ready" if self.player.dash_cooldown <= 0 else f"Dash {self.player.dash_cooldown:.1f}s"
        dash_color = (140, 255, 220) if self.player.dash_cooldown <= 0 else (220, 140, 255)
        draw_text(screen, dash_text, 580, 34, dash_color, small_font)
        draw_text(screen, f"Score: {self.player.score}", 700, 34)
        draw_text(screen, f"Coins: {self.player.coins}", 580, 58, (255, 235, 120), small_font)
        draw_text(screen, f"Class: {self.player.class_type}", 700, 58, (180, 210, 255), small_font)
        draw_text(screen, "S save | L load | ESC quit | SPACE dash", 850, 17, (180, 190, 210), small_font)

        if self.message:
            draw_text(screen, self.message, 20, 62, (255, 220, 120), small_font)

    def draw_upgrade_menu(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        screen.blit(overlay, (0, 0))
        draw_text(screen, "LEVEL UP - choose an upgrade", WIDTH//2 - 270, 150, TEXT, big_font)
        for i, up in enumerate(self.upgrade_choices):
            x = WIDTH//2 - 380 + i * 255
            y = 270
            rect = pygame.Rect(x, y, 230, 180)
            pygame.draw.rect(screen, (35, 42, 70), rect, border_radius=18)
            pygame.draw.rect(screen, (100, 190, 255), rect, 3, border_radius=18)
            draw_text(screen, f"{i+1}. {up.name}", x+18, y+28)
            draw_text(screen, up.desc, x+18, y+78, (205, 215, 240), small_font)

    def draw_menu(self):
        screen.fill(BG)
        draw_text(screen, "CYBER DUNGEON", WIDTH//2 - 260, 165, PLAYER, big_font)
        draw_text(screen, "Neon Survival Roguelike", WIDTH//2 - 145, 230)
        draw_text(screen, "Move: WASD     Shoot: Mouse     Save: S     Load: L", WIDTH//2 - 280, 310)
        draw_text(screen, "Choose class: 1-Sharpshooter  2-Tank  3-Scout", WIDTH//2 - 270, 345, (180, 190, 210), small_font)
        draw_text(screen, f"Selected: {CLASS_OPTIONS[self.selected_class][0]} - {CLASS_OPTIONS[self.selected_class][1]}", WIDTH//2 - 290, 375, ORB, small_font)
        draw_text(screen, "Press ENTER to start", WIDTH//2 - 125, 415, ORB)
        draw_text(screen, "Press T for shop", WIDTH//2 - 125, 445, (150, 220, 255), small_font)
        draw_text(screen, f"Coins: {self.player.coins}", WIDTH//2 - 125, 480, (255, 235, 120), small_font)
        draw_text(screen, "This is a real playable game: waves, upgrades, enemies, boss fights, save/load.", WIDTH//2 - 390, 510, (180, 190, 210), small_font)

    def draw_shop(self):
        screen.fill(BG)
        draw_text(screen, "CYBER DUNGEON SHOP", WIDTH//2 - 260, 125, ORB, big_font)
        draw_text(screen, f"Coins: {self.player.coins}", WIDTH//2 - 140, 190, (255, 235, 120), small_font)
        for i, skin in enumerate(SKINS):
            x = 140 + i * 240
            y = 245
            rect = pygame.Rect(x, y, 220, 220)
            pygame.draw.rect(screen, (30, 38, 60), rect, border_radius=18)
            pygame.draw.rect(screen, (120, 220, 255), rect, 2, border_radius=18)
            draw_text(screen, f"{i+1}. {skin['name']}", x + 18, y + 20)
            cost_text = "Owned" if i in self.player.unlocked_skins else f"Cost {skin['cost']}"
            cost_color = (140, 240, 150) if i in self.player.unlocked_skins else (255, 205, 120)
            draw_text(screen, cost_text, x + 18, y + 50, cost_color)
            if i == self.player.skin_index:
                draw_text(screen, "Equipped", x + 18, y + 80, (120, 255, 220), small_font)
            pygame.draw.circle(screen, skin['color'], (x + 110, y + 140), 42)
            pygame.draw.circle(screen, skin['accent'], (x + 110, y + 140), 18)
        draw_text(screen, "Buy or equip with 1-4. Press B to return.", WIDTH//2 - 210, 500, (180, 190, 210), small_font)

    def buy_or_select_skin(self, index):
        if 0 <= index < len(SKINS):
            skin = SKINS[index]
            if index in self.player.unlocked_skins:
                self.player.equip_skin(index)
                self.set_message(f"Equipped {skin['name']}.")
            else:
                cost = skin.get('cost', 0)
                if self.player.coins >= cost:
                    self.player.coins -= cost
                    self.player.unlocked_skins.append(index)
                    self.player.equip_skin(index)
                    self.set_message(f"Purchased {skin['name']}!")
                else:
                    self.set_message("Not enough coins.")

    def draw_gameover(self):
        screen.fill(BG)
        draw_text(screen, "GAME OVER", WIDTH//2 - 155, 210, ENEMY, big_font)
        draw_text(screen, f"Score: {self.player.score}", WIDTH//2 - 60, 300)
        draw_text(screen, f"Reached Wave: {self.wave}", WIDTH//2 - 85, 335)
        draw_text(screen, "Press R to restart", WIDTH//2 - 95, 400, ORB)

    def draw(self):
        if self.state == "menu":
            self.draw_menu()
            return
        if self.state == "shop":
            self.draw_shop()
            return
        if self.state == "gameover":
            self.draw_gameover()
            return

        screen.fill(BG)
        self.draw_map()
        for hazard in self.hazards:
            hazard.draw(self.camera)
        for item in self.point_items:
            item.draw(self.camera)
        for boost in self.health_boosts:
            boost.draw(self.camera)
        for orb in self.orbs:
            orb.draw(self.camera)
        for bullet in self.bullets:
            bullet.draw(self.camera)
        for bullet in self.enemy_bullets:
            bullet.draw(self.camera)
        for enemy in self.enemies:
            enemy.draw(self.camera)
        self.player.draw(self.camera)
        for p in self.particles:
            p.draw(self.camera)
        self.draw_hud()
        if self.upgrade_menu:
            self.draw_upgrade_menu()

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            pygame.quit()
            raise SystemExit

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                pygame.quit()
                raise SystemExit

            if self.state == "menu":
                if event.key == pygame.K_RETURN:
                    self.state = "playing"
                elif event.key == pygame.K_t:
                    self.state = "shop"
                elif event.key == pygame.K_1:
                    self.selected_class = 0
                elif event.key == pygame.K_2:
                    self.selected_class = 1
                elif event.key == pygame.K_3:
                    self.selected_class = 2

            elif self.state == "shop":
                if event.key == pygame.K_b:
                    self.state = "menu"
                elif event.key in [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4]:
                    self.buy_or_select_skin(event.key - pygame.K_1)

            elif self.state == "gameover" and event.key == pygame.K_r:
                self.new_game()
                self.state = "playing"

            elif self.state == "playing":
                if event.key == pygame.K_s:
                    self.save()
                    self.message = "Game saved."
                if event.key == pygame.K_l:
                    self.load()
                if self.upgrade_menu and event.key in [pygame.K_1, pygame.K_2, pygame.K_3]:
                    self.apply_upgrade(event.key - pygame.K_1)

    def run(self):
        while True:
            dt = clock.tick(FPS) / 1000
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
            pygame.display.flip()

if __name__ == "__main__":
    Game().run()