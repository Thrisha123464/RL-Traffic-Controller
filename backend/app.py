import asyncio
import random
import numpy as np
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="RL Traffic Controller Gateway")

# Enable CORS for frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ==========================================
# 1. SIMULATED BACKEND SERVERS
# ==========================================
class Server:
    def __init__(self, id, name, speed_factor, max_capacity):
        self.id = id
        self.name = name
        self.speed_factor = speed_factor  # Lower is faster (processing delay coefficient)
        self.max_capacity = max_capacity  # Max requests before performance drop
        self.current_load = 10.0          # Initial baseline active connections

    def process_traffic(self, incoming_requests):
        self.current_load += incoming_requests
        
        # Calculate latency
        base_latency = self.current_load * self.speed_factor
        
        # Overload penalty calculation
        is_overloaded = self.current_load > self.max_capacity
        if is_overloaded:
            latency = base_latency * 3.0  # Latency spikes severely
        else:
            latency = base_latency

        return round(latency, 2), is_overloaded

    def cool_down(self):
        # Naturally process ongoing jobs over time
        reduction = random.uniform(5, 12) / (self.speed_factor * 10)
        self.current_load = max(5.0, round(self.current_load - reduction, 2))

# Initialize 3 diverse servers
servers = [
    Server(id=0, name="Server-Alpha (Fast/Med Cap)", speed_factor=0.08, max_capacity=70),
    Server(id=1, name="Server-Beta (UltraFast/High Cap)", speed_factor=0.04, max_capacity=140),
    Server(id=2, name="Server-Gamma (Slow/Low Cap)", speed_factor=0.25, max_capacity=40)
]

# ==========================================
# 2. REINFORCEMENT LEARNING AGENT
# ==========================================
class QLearningRouter:
    def __init__(self, action_space_size=3, bucket_count=10):
        self.actions = action_space_size
        self.buckets = bucket_count
        self.alpha = 0.2    # Learning Rate
        self.gamma = 0.95   # Discount Factor
        self.epsilon = 0.1  # Exploration Rate
        
        # Q-Table dimensions: [Server0_Load, Server1_Load, Server2_Load, Action]
        self.q_table = np.zeros((self.buckets, self.buckets, self.buckets, self.actions))

    def _discretize(self, loads):
        """Maps continuous metrics into discrete buckets for the Q-Table grid"""
        indices = []
        for load in loads:
            idx = int((load / 150.0) * (self.buckets - 1))
            indices.append(np.clip(idx, 0, self.buckets - 1))
        return tuple(indices)

    def choose_action(self, loads):
        if random.uniform(0, 1) < self.epsilon:
            return random.randint(0, self.actions - 1)  # Explore random server
        
        state_idx = self._discretize(loads)
        return int(np.argmax(self.q_table[state_idx]))  # Exploit learned policy

    def learn(self, old_loads, action, reward, new_loads):
        old_idx = self._discretize(old_loads)
        new_idx = self._discretize(new_loads)
        
        best_next_action = np.argmax(self.q_table[new_idx])
        td_target = reward + self.gamma * self.q_table[new_idx][best_next_action]
        
        # Bellman equation step
        self.q_table[old_idx][action] += self.alpha * (td_target - self.q_table[old_idx][action])

router = QLearningRouter()

# Historical analytics for the UI
history = {"total_requests": 0, "routing_log": []}

# Background routine mimicking server cooldown cycles
async def background_server_ticker():
    while True:
        for s in servers:
            s.cool_down()
        await asyncio.sleep(1.5)

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(background_server_ticker())

# ==========================================
# 3. REST API ENDPOINTS
# ==========================================
@app.post("/api/request")
async def route_incoming_request():
    """Simulates a heavy batch of incoming user requests being dynamically routed."""
    global history
    history["total_requests"] += 1
    
    # Extract current system environment state
    current_loads = [s.current_load for s in servers]
    
    # AI selects destination server
    selected_action = router.choose_action(current_loads)
    target_server = servers[selected_action]
    
    # Simulate a sudden incoming burst scale
    incoming_burst = random.uniform(8.0, 20.0)
    
    # Process the request and measure impact
    latency, overloaded = target_server.process_traffic(incoming_burst)
    resulting_loads = [s.current_load for s in servers]
    
    # Calculate step rewards
    reward = 25.0 - latency
    if overloaded:
        reward -= 60.0  # Heavy penalty for degradation
        
    # Teach the AI agent based on the consequences
    router.learn(current_loads, selected_action, reward, resulting_loads)
    
    log_entry = {
        "request_id": history["total_requests"],
        "routed_to": target_server.name,
        "latency_ms": latency,
        "was_overloaded": overloaded,
        "reward_given": round(reward, 2)
    }
    
    # Limit log history stack size
    history["routing_log"].insert(0, log_entry)
    if len(history["routing_log"]) > 10:
        history["routing_log"].pop()
        
    return log_entry

@app.get("/api/status")
async def get_system_status():
    """Returns real-time status matrices for frontend rendering."""
    return {
        "servers": [
            {
                "id": s.id,
                "name": s.name,
                "load": s.current_load,
                "capacity": s.max_capacity,
                "status": "OVERLOADED" if s.current_load > s.max_capacity else "HEALTHY"
            } for s in servers
        ],
        "history": history["routing_log"],
        "metrics": {
            "total_processed": history["total_requests"],
            "exploration_rate": round(router.epsilon, 2)
        }
    }

if __name__ == "__main__":
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)