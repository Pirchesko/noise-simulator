#!/usr/bin/env python3
"""
Модуль с моделями данных и функциями генерации
"""

import random
import math
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field

# Определяем спектры и их диапазоны частот
SPECTRA_RANGES = {
    'octave': [
        [45, 90], [90, 180], [180, 355], [355, 710],
        [710, 1400], [1400, 2800], [2800, 5600], [5600, 11200]
    ],
    '1/3 octave': [
        [1.79, 2.24], [2.24, 2.81], [2.81, 3.55], [3.55, 4.77], [4.77, 5.61],
        [5.61, 7.1], [7.1, 8.9], [8.9, 11.2], [11.2, 14.1], [14.1, 17.9],
        [17.9, 22.4], [22.4, 28.1], [28.1, 35.5], [35.5, 44.7], [44.7, 56.1],
        [56.1, 71], [71, 89], [89, 112], [112, 141], [141, 179], [179, 224],
        [224, 281], [281, 355], [355, 447], [447, 561], [561, 710], [710, 895],
        [895, 1120], [1120, 1410], [1410, 1790], [1790, 2240], [2240, 2810],
        [2810, 3550], [3550, 4470], [4470, 5610], [5610, 7100], [7100, 8950], [8950, 11200]
    ],
    'brainwave': [
        [0.5, 4], [4, 8], [8, 12], [12, 30], [30, 100]
    ]
}

@dataclass
class Station:
    """Модель станции мониторинга"""
    id: str
    gps_coords: str
    
    def __post_init__(self):
        """Валидация после инициализации"""
        if not self.id or not self.gps_coords:
            raise ValueError("Station id and gps_coords are required")

def generate_hyperbolic_duration(min_duration: float, max_duration: float) -> float:
    """
    Генерирует длительность события с гиперболическим распределением.
    
    Формула: t = a + (b - a) * random.random()^k, где k > 1
    При k > 1 получаем больше коротких значений
    
    Args:
        min_duration: Минимальная длительность
        max_duration: Максимальная длительность
    
    Returns:
        Длительность события в секундах
    """
    # Параметр степени для гиперболического распределения (чем больше, тем короче события)
    # Используем 2.0 для хорошего баланса
    k = 2.0
    
    # Генерируем случайное число от 0 до 1 с гиперболическим смещением
    r = random.random()
    # Преобразуем: чем ближе r к 1, тем ближе значение к max_duration
    # r^k дает больше маленьких значений
    t = min_duration + (max_duration - min_duration) * (r ** k)
    
    # Округляем до 1 десятичного знака для реалистичности
    return round(t, 1)

def generate_random_interval(min_interval: int, max_interval: int) -> int:
    """
    Генерирует случайный интервал между событиями.
    
    Args:
        min_interval: Минимальный интервал в секундах
        max_interval: Максимальный интервал в секундах
    
    Returns:
        Интервал в секундах
    """
    return random.randint(min_interval, max_interval)

def generate_noise_values(noise_range: List[float], threshold: float) -> Tuple[float, float, float]:
    """
    Генерирует min, max, avg для одного диапазона частот.
    
    Args:
        noise_range: Список [min_possible, max_possible] значений шума
        threshold: Пороговое значение
    
    Returns:
        Кортеж (min_value, max_value, avg_value)
    """
    min_possible, max_possible = noise_range
    
    # Генерируем min от min_possible до max_possible
    min_val = round(random.uniform(min_possible, max_possible), 1)
    
    # Генерируем max от min до max_possible
    max_val = round(random.uniform(min_val, max_possible), 1)
    
    # Генерируем avg между min и max
    avg_val = round(random.uniform(min_val, max_val), 1)
    
    return min_val, max_val, avg_val

def generate_info(spectre_type: str, threshold: float, noise_range: List[float]) -> List[Dict[str, Any]]:
    """
    Генерирует info-данные для end_noise_event.
    
    Args:
        spectre_type: Тип спектра ('octave', '1/3 octave', 'brainwave')
        threshold: Пороговое значение (13.0 dB)
        noise_range: Диапазон значений шума [min, max]
    
    Returns:
        Список словарей с данными о превышениях
    """
    if spectre_type not in SPECTRA_RANGES:
        raise ValueError(f"Unknown spectre type: {spectre_type}")
    
    ranges = SPECTRA_RANGES[spectre_type]
    info_list = []
    
    for diapason in ranges:
        # Генерируем случайные значения шума
        min_val, max_val, avg_val = generate_noise_values(noise_range, threshold)
        
        # Включаем диапазон только если есть превышение порога
        if max_val > threshold:
            info_list.append({
                "diapason": diapason,
                "min": min_val,
                "max": max_val,
                "avg": avg_val,
                "threshold": threshold
            })
    
    return info_list

def create_begin_event_payload(
    event_id: int,
    station: Station,
    spectre_type: str,
    channel_id: str,
    description: str = "Превышение допустимого уровня шума (имитация)"
) -> Dict[str, Any]:
    """
    Создает payload для begin_noise_event.
    
    Args:
        event_id: Уникальный идентификатор события
        station: Объект станции
        spectre_type: Тип спектра
        channel_id: ID канала
        description: Описание события
    
    Returns:
        Словарь с данными для отправки
    """
    current_time = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    
    return {
        "msg": {
            "description": description,
            "timestamp": current_time,
            "payload": {
                "event": "begin_noise_event",
                "event_id": event_id,
                "spectre": spectre_type,
                "source": {
                    "gps_coords": station.gps_coords,
                    "gps_time": current_time,
                    "station_id": station.id,
                    "channel_id": channel_id
                }
            }
        }
    }

def create_end_event_payload(
    event_id: int,
    station: Station,
    spectre_type: str,
    channel_id: str,
    info_data: List[Dict[str, Any]],
    description: str = "Превышение допустимого уровня шума (имитация)"
) -> Dict[str, Any]:
    """
    Создает payload для end_noise_event.
    
    Args:
        event_id: Уникальный идентификатор события
        station: Объект станции
        spectre_type: Тип спектра
        channel_id: ID канала
        info_data: Список диапазонов с превышениями
        description: Описание события
    
    Returns:
        Словарь с данными для отправки
    """
    current_time = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    
    return {
        "msg": {
            "description": description,
            "timestamp": current_time,
            "payload": {
                "event": "end_noise_event",
                "event_id": event_id,
                "spectre": spectre_type,
                "source": {
                    "gps_coords": station.gps_coords,
                    "gps_time": current_time,
                    "station_id": station.id,
                    "channel_id": channel_id
                },
                "info": info_data
            }
        }
    }

def select_random_channel(channels: List[str]) -> str:
    """
    Выбирает случайный канал из списка.
    
    Args:
        channels: Список доступных каналов
    
    Returns:
        Случайный канал
    """
    return random.choice(channels)

def select_random_spectre() -> str:
    """
    Выбирает случайный тип спектра.
    
    Returns:
        Случайный тип спектра
    """
    return random.choice(list(SPECTRA_RANGES.keys()))

# Функции для тестирования
if __name__ == "__main__":
    print("Testing models.py...")
    print("-" * 50)
    
    # Тестируем создание станции
    station = Station(id="test_station_1", gps_coords="54.84327,83.089945")
    print(f"✓ Station created: {station.id} at {station.gps_coords}")
    
    # Тестируем генерацию длительности
    for _ in range(10):
        duration = generate_hyperbolic_duration(1, 10)
        print(f"  Duration: {duration} sec")
    
    # Тестируем генерацию info для разных спектров
    threshold = 13.0
    noise_range = [0.0, 15.0]
    
    for spectre in ['octave', '1/3 octave', 'brainwave']:
        info = generate_info(spectre, threshold, noise_range)
        print(f"\n✓ {spectre}: generated {len(info)} exceedances out of {len(SPECTRA_RANGES[spectre])} ranges")
        if info:
            print(f"  Example: {info[0]}")
    
    # Тестируем создание событий
    event_id = 1
    channel = "CH0"
    spectre = "octave"
    
    # Создаем info для теста
    info_data = generate_info(spectre, threshold, noise_range)
    
    # Begin event
    begin_payload = create_begin_event_payload(event_id, station, spectre, channel)
    print(f"\n✓ Begin event created: {begin_payload['msg']['payload']['event']}")
    
    # End event
    end_payload = create_end_event_payload(event_id, station, spectre, channel, info_data)
    print(f"✓ End event created with {len(info_data)} exceedances")
    
    print("\n✓ All tests passed!")