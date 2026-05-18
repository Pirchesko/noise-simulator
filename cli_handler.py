#!/usr/bin/env python3
"""
Модуль для обработки командной строки и однократной генерации событий
"""

import argparse
import sys
import logging
import random
import time
from typing import Dict, Any, Optional, Tuple

from models import (
    Station, generate_hyperbolic_duration, generate_info,
    create_begin_event_payload, create_end_event_payload,
    select_random_channel, select_random_spectre
)
from api_client import send_event

logger = logging.getLogger(__name__)

def parse_arguments() -> argparse.Namespace:
    """
    Парсит аргументы командной строки.
    
    Returns:
        Объект с аргументами
    """
    parser = argparse.ArgumentParser(
        description="Генератор имитационных шумовых событий для системы мониторинга 'Сигма'",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  # Демон-режим (многопоточная генерация)
  python simulator.py
  
  # Однократная генерация со случайными параметрами
  python simulator.py --once
  
  # Однократная генерация с указанными параметрами
  python simulator.py --once --station test_station_1 --spectre octave --duration 5
  
  # Однократная генерация с указанием канала
  python simulator.py --once --station test_station_2 --channel CH3 --spectre brainwave
        """
    )
    
    parser.add_argument(
        '--once',
        action='store_true',
        help='Режим однократной генерации (одно событие)'
    )
    
    parser.add_argument(
        '--station',
        type=str,
        help='ID станции (если не указан, выбирается случайная)'
    )
    
    parser.add_argument(
        '--spectre',
        type=str,
        choices=['octave', '1/3 octave', 'brainwave'],
        help='Тип спектра (если не указан, выбирается случайный)'
    )
    
    parser.add_argument(
        '--channel',
        type=str,
        help='ID канала (если не указан, выбирается случайный)'
    )
    
    parser.add_argument(
        '--duration',
        type=float,
        help='Длительность события в секундах (если не указана, генерируется случайно от 1 до 10)'
    )
    
    return parser.parse_args()

def select_station(config: Dict[str, Any], station_id: Optional[str] = None) -> Station:
    """
    Выбирает станцию из конфигурации.
    
    Args:
        config: Конфигурация приложения
        station_id: ID станции (если None, выбирается случайная)
    
    Returns:
        Объект Station
    
    Raises:
        ValueError: Если станция с указанным ID не найдена
    """
    if station_id:
        # Ищем станцию по ID
        for station_config in config['stations']:
            if station_config['id'] == station_id:
                return Station(
                    id=station_config['id'],
                    gps_coords=station_config['gps_coords']
                )
        raise ValueError(f"Station with id '{station_id}' not found in config")
    else:
        # Выбираем случайную станцию
        station_config = random.choice(config['stations'])
        return Station(
            id=station_config['id'],
            gps_coords=station_config['gps_coords']
        )

def select_channel(config: Dict[str, Any], channel_id: Optional[str] = None) -> str:
    """
    Выбирает канал из конфигурации.
    
    Args:
        config: Конфигурация приложения
        channel_id: ID канала (если None, выбирается случайный)
    
    Returns:
        ID канала
    
    Raises:
        ValueError: Если канал с указанным ID не найден
    """
    if channel_id:
        if channel_id not in config['channels']:
            raise ValueError(f"Channel '{channel_id}' not found in config. Available: {config['channels']}")
        return channel_id
    else:
        return random.choice(config['channels'])

def select_spectre(spectre_type: Optional[str] = None) -> str:
    """
    Выбирает тип спектра.
    
    Args:
        spectre_type: Тип спектра (если None, выбирается случайный)
    
    Returns:
        Тип спектра
    """
    if spectre_type:
        return spectre_type
    else:
        return select_random_spectre()

def select_duration(config: Dict[str, Any], duration: Optional[float] = None) -> float:
    """
    Выбирает длительность события.
    
    Args:
        config: Конфигурация приложения
        duration: Длительность в секундах (если None, генерируется случайно)
    
    Returns:
        Длительность события
    """
    if duration is not None:
        # Проверяем, что длительность в допустимом диапазоне
        min_dur = config['generation']['min_duration_seconds']
        max_dur = config['generation']['max_duration_seconds']
        if duration < min_dur or duration > max_dur:
            logger.warning(f"Duration {duration}s is outside recommended range {min_dur}-{max_dur}s")
        return duration
    else:
        return generate_hyperbolic_duration(
            config['generation']['min_duration_seconds'],
            config['generation']['max_duration_seconds']
        )

def generate_single_event(
    config: Dict[str, Any],
    station: Station,
    spectre_type: str,
    channel_id: str,
    duration: float,
    event_id: int
) -> bool:
    """
    Генерирует одно событие (begin + wait + end).
    
    Args:
        config: Конфигурация приложения
        station: Объект станции
        spectre_type: Тип спектра
        channel_id: ID канала
        duration: Длительность события
        event_id: ID события
    
    Returns:
        True если успешно, False если ошибка
    """
    logger.info("=" * 60)
    logger.info("Single Event Generation Mode")
    logger.info("=" * 60)
    logger.info(f"Event ID: {event_id}")
    logger.info(f"Station: {station.id} ({station.gps_coords})")
    logger.info(f"Spectre: {spectre_type}")
    logger.info(f"Channel: {channel_id}")
    logger.info(f"Duration: {duration} seconds")
    logger.info("")
    
    # Создаем и отправляем begin событие
    logger.info("→ Sending BEGIN event...")
    begin_payload = create_begin_event_payload(
        event_id=event_id,
        station=station,
        spectre_type=spectre_type,
        channel_id=channel_id
    )
    
    success, status_code, response = send_event(
        begin_payload,
        config['api']['endpoint'],
        config['api']['timeout_seconds']
    )
    
    if not success:
        logger.error(f"✗ BEGIN event failed: status={status_code}, response={response}")
        return False
    
    logger.info(f"✓ BEGIN event sent successfully: status={status_code}")
    
    # Ждем длительность события
    logger.info(f"→ Waiting for {duration} seconds (simulating event duration)...")
    time.sleep(duration)
    
    # Генерируем info данные для end события
    info_data = generate_info(
        spectre_type,
        config['threshold_db'],
        config['noise_range']
    )
    
    logger.info(f"  Generated {len(info_data)} exceedances (max > {config['threshold_db']} dB)")
    
    # Создаем и отправляем end событие
    logger.info("→ Sending END event...")
    end_payload = create_end_event_payload(
        event_id=event_id,
        station=station,
        spectre_type=spectre_type,
        channel_id=channel_id,
        info_data=info_data
    )
    
    success, status_code, response = send_event(
        end_payload,
        config['api']['endpoint'],
        config['api']['timeout_seconds']
    )
    
    if success:
        logger.info(f"✓ END event sent successfully: status={status_code}")
        logger.info("")
        logger.info("=" * 60)
        logger.info("Single event generation completed successfully!")
        logger.info("=" * 60)
        return True
    else:
        logger.error(f"✗ END event failed: status={status_code}, response={response}")
        return False

def run_single_event_mode(config: Dict[str, Any], args: argparse.Namespace) -> int:
    """
    Запускает режим однократной генерации.
    
    Args:
        config: Конфигурация приложения
        args: Аргументы командной строки
    
    Returns:
        Код возврата (0 - успех, 1 - ошибка)
    """
    try:
        # Выбираем параметры для события
        station = select_station(config, args.station)
        channel = select_channel(config, args.channel)
        spectre = select_spectre(args.spectre)
        duration = select_duration(config, args.duration)
        
        # Генерируем ID события (используем случайный для однократного режима)
        event_id = random.randint(10000, 99999)
        
        # Генерируем событие
        success = generate_single_event(
            config=config,
            station=station,
            spectre_type=spectre,
            channel_id=channel,
            duration=duration,
            event_id=event_id
        )
        
        return 0 if success else 1
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        return 1
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return 1