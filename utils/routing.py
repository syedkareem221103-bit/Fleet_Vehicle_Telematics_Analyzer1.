import heapq
import math
from typing import Dict, List, Optional, Tuple


INDIAN_CITIES: Dict[str, Tuple[float, float]] = {
    "Mysuru": (12.2958, 76.6394),
    "Bengaluru": (12.9716, 77.5946),
    "Chennai": (13.0827, 80.2707),
    "Hyderabad": (17.3850, 78.4867),
    "Mumbai": (19.0760, 72.8777),
    "Pune": (18.5204, 73.8567),
    "Coimbatore": (11.0168, 76.9558),
    "Kochi": (9.9312, 76.2673),
    "Hubballi": (15.3647, 75.1240),
    "Mangaluru": (12.9141, 74.8560),
    "Nagpur": (21.1458, 79.0882),
    "Delhi": (28.6139, 77.2090),
}

# Approximate shortest NH corridor distances (km) between major hubs
HIGHWAY_GRAPH: Dict[str, Dict[str, float]] = {
    "Mysuru": {"Bengaluru": 144.8, "Coimbatore": 203.0, "Mangaluru": 255.0, "Hubballi": 425.0},
    "Bengaluru": {"Mysuru": 144.8, "Chennai": 346.5, "Hyderabad": 575.0, "Hubballi": 412.0, "Coimbatore": 365.0},
    "Chennai": {"Bengaluru": 346.5, "Hyderabad": 626.0, "Coimbatore": 506.0},
    "Hyderabad": {"Bengaluru": 575.0, "Chennai": 626.0, "Pune": 558.0, "Nagpur": 501.0},
    "Pune": {"Mumbai": 149.0, "Hyderabad": 558.0, "Hubballi": 428.0},
    "Mumbai": {"Pune": 149.0, "Nagpur": 815.0, "Delhi": 1415.0},
    "Hubballi": {"Bengaluru": 412.0, "Pune": 428.0, "Mysuru": 425.0, "Mangaluru": 360.0},
    "Coimbatore": {"Mysuru": 203.0, "Bengaluru": 365.0, "Kochi": 192.0, "Chennai": 506.0},
    "Kochi": {"Coimbatore": 192.0, "Mangaluru": 420.0},
    "Mangaluru": {"Mysuru": 255.0, "Hubballi": 360.0, "Kochi": 420.0},
    "Nagpur": {"Hyderabad": 501.0, "Mumbai": 815.0, "Delhi": 1030.0},
    "Delhi": {"Nagpur": 1030.0, "Mumbai": 1415.0},
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two coordinates."""
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _dijkstra_city_path(origin: str, dest: str) -> Optional[Tuple[float, List[str]]]:
    if origin not in HIGHWAY_GRAPH or dest not in HIGHWAY_GRAPH:
        return None
    if origin == dest:
        return 0.0, [origin]

    pq: List[Tuple[float, str, List[str]]] = [(0.0, origin, [origin])]
    visited: Dict[str, float] = {}

    while pq:
        cost, node, path = heapq.heappop(pq)
        if node == dest:
            return cost, path
        if node in visited and visited[node] <= cost:
            continue
        visited[node] = cost
        for nxt, weight in HIGHWAY_GRAPH[node].items():
            new_cost = cost + weight
            if nxt not in visited or new_cost < visited[nxt]:
                heapq.heappush(pq, (new_cost, nxt, path + [nxt]))
    return None


def compute_optimal_route(
    origin_name: str,
    origin_lat: float,
    origin_lon: float,
    dest_name: str,
    dest_lat: float,
    dest_lon: float,
    mileage_km_per_l: float = 4.0,
) -> Dict[str, object]:
    """
    Compute the shortest optimal route distance (km), waypoint path,
    and estimated fuel budget (liters).
    """
    city_result = _dijkstra_city_path(origin_name, dest_name)

    if city_result is not None:
        distance_km, waypoint_names = city_result
        waypoints = [
            {"name": name, "lat": INDIAN_CITIES[name][0], "lon": INDIAN_CITIES[name][1]}
            for name in waypoint_names
        ]
        corridor_mode = "NH Corridor Shortest Path (Dijkstra)"
    else:
        straight_km = haversine_km(origin_lat, origin_lon, dest_lat, dest_lon)
        # Apply standard 1.18 road curvature multiplier for custom GPS coordinates
        distance_km = round(straight_km * 1.18, 2)
        waypoints = [
            {"name": origin_name, "lat": origin_lat, "lon": origin_lon},
            {"name": dest_name, "lat": dest_lat, "lon": dest_lon},
        ]
        corridor_mode = "Geodesic Road-Adjusted Vector"

    distance_km = round(float(distance_km), 2)
    safe_mileage = max(mileage_km_per_l, 1.0)
    estimated_fuel_l = round(distance_km / safe_mileage, 2)
    est_duration_hrs = round(distance_km / 58.0, 2) if distance_km > 0 else 0.0

    return {
        "shortest_distance_km": distance_km,
        "estimated_fuel_l": estimated_fuel_l,
        "estimated_duration_hrs": est_duration_hrs,
        "waypoints": waypoints,
        "corridor_mode": corridor_mode,
    }
