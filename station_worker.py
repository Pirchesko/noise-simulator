#!/usr/bin/env python3
"""
Модуль для работы станции в отдельном потоке
"""

import threading
import time
import logging
import random
from typing import Dict, Any, Optional
from datetime import datetime

from models import (
    Station, generate_hyperbolic_duration, generate_info,
    create_begin_event_payload, create_end_event_payload,
    select_random_channel, select_random_spectre
)
from api_client import send_event

logger = logging.getLogger(__name__)

class StationWorker(threading.Thread):
    """
    Поток для генерации событий от одной станции.
    """
    
    def __init__(
        self,
        station: Station,
        config: Dict[str, Any],
        event_counter: Dict[str, int],
        counter_lock: threading.Lock,
        stop_event: threading.Event
    ):
        """
        Инициализация рабочего потока станции.
        
        Args:
            station: Объект станции
            config: Конфигурация приложения
            event_counter: Словарь с глобальным счетчиком событий {'value': int}
            counter_lock: Блокировка для доступа к счетчику
            stop_event: Событие для остановки потока
        """
        super().__init__(name=f"Station-{station.id}")
        self.station = station
        self.config = config
        self.event_counter = event_counter
        self.counter_lock = counter_lock
        self.stop_event = stop_event
        self.stats = {
            'events_generated': 0,
            'errors': 0
        }
    
    def _get_next_event_id(self) -> int:
        """
        Получает следующий глобальный ID события.
        
        Returns:
            Следующий ID события
        """
        with self.counter_lock:
            self.event_counter['value'] += 1
            return self.event_counter['value']
    
    def _send_begin_event(self, event_id: int, spectre: str, channel: str) -> bool:
        """
        Отправляет begin событие.
        
        Returns:
            True если успешно, False если ошибка
        """
        payload = create_begin_event_payload(
            event_id=event_id,
            station=self.station,
            spectre_type=spectre,
            channel_id=channel
        )
        
        success, status_code, response = send_event(
            payload,
            self.config['api']['endpoint'],
            self.config['api']['timeout_seconds']
        )
        
        if success:
            logger.info(f"Event sent: id={event_id}, station={self.station.id}, "
                       f"channel={channel}, type=begin, spectre={spectre}, status={status_code}")
        else:
            logger.error(f"Failed to send begin event: id={event_id}, station={self.station.id}, "
                        f"error={response}")
            self.stats['errors'] += 1
        
        return success
    
    def _send_end_event(self, event_id: int, spectre: str, channel: str, duration: float) -> bool:
        """
        Отправляет end событие с сгенерированными данными о превышениях.
        
        Returns:
            True если успешно, False если ошибка
        """
        # Генерируем info данные для этого события
        info_data = generate_info(
            spectre,
            self.config['threshold_db'],
            self.config['noise_range']
        )
        
        payload = create_end_event_payload(
            event_id=event_id,
            station=self.station,
            spectre_type=spectre,
            channel_id=channel,
            info_data=info_data
        )
        
        success, status_code, response = send_event(
            payload,
            self.config['api']['endpoint'],
            self.config['api']['timeout_seconds']
        )
        
        if success:
            logger.info(f"Event sent: id={event_id}, station={self.station.id}, "
                       f"channel={channel}, type=end, spectre={spectre}, "
                       f"duration={duration}s, exceedances={len(info_data)}, status={status_code}")
        else:
            logger.error(f"Failed to send end event: id={event_id}, station={self.station.id}, "
                        f"error={response}")
            self.stats['errors'] += 1
        
        return success
    
    def _generate_event(self) -> None:
        """
        Генерирует одно полное событие (begin + duration + end).
        """
        # Выбираем случайные параметры для события
        spectre = select_random_spectre()
        channel = select_random_channel(self.config['channels'])
        duration = generate_hyperbolic_duration(
            self.config['generation']['min_duration_seconds'],
            self.config['generation']['max_duration_seconds']
        )
        
        # Получаем уникальный ID события
        event_id = self._get_next_event_id()
        
        logger.debug(f"Station {self.station.id}: generating event {event_id}, "
                    f"spectre={spectre}, channel={channel}, duration={duration}s")
        
        # Отправляем begin событие
        if not self._send_begin_event(event_id, spectre, channel):
            return  # Если begin не отправился, не продолжаем
        
        # Ждем длительность события
        time.sleep(duration)
        
        # Отправляем end событие
        self._send_end_event(event_id, spectre, channel, duration)
        
        self.stats['events_generated'] += 1
    
    def _get_initial_delay(self) -> int:
        """
        Генерирует случайную задержку перед первым событием из интервала между событиями.
        
        Returns:
            Задержка в секундах
        """
        import random
        min_interval = self.config['generation']['min_interval_seconds']
        max_interval = self.config['generation']['max_interval_seconds']
        return random.randint(min_interval, max_interval)
    
    def run(self):
        """
        Основной цикл работы потока станции.
        """
        logger.info(f"Station {self.station.id} started at {self.station.gps_coords}")
        
        # Генерируем случайную задержку перед первым событием
        initial_delay = self._get_initial_delay()
        logger.info(f"Station {self.station.id}: initial delay {initial_delay} seconds before first event")
        
        # Ждем начальную задержку с возможностью остановки
        if not self._wait_with_stop(initial_delay):
            logger.info(f"Station {self.station.id}: stopped during initial delay")
            return
        
        # Основной цикл генерации событий
        while not self.stop_event.is_set():
            try:
                # Генерируем событие
                self._generate_event()
                
                # Генерируем интервал до следующего события
                min_interval = self.config['generation']['min_interval_seconds']
                max_interval = self.config['generation']['max_interval_seconds']
                interval = random.randint(min_interval, max_interval)
                
                logger.debug(f"Station {self.station.id}: waiting {interval} seconds until next event")
                
                # Ждем интервал между событиями
                if not self._wait_with_stop(interval):
                    break
                    
            except Exception as e:
                logger.error(f"Station {self.station.id}: unexpected error in event loop: {e}", exc_info=True)
                self.stats['errors'] += 1
                # При ошибке ждем 60 секунд и продолжаем
                if not self._wait_with_stop(60):
                    break
        
        # Логируем финальную статистику для станции
        logger.info(f"Station {self.station.id} stopped: generated {self.stats['events_generated']} events, "
                   f"{self.stats['errors']} errors")
    
    def _wait_with_stop(self, seconds: int) -> bool:
        """
        Ожидание с возможностью досрочной остановки.
        
        Args:
            seconds: Количество секунд для ожидания
            
        Returns:
            True если ожидание завершилось по таймауту,
            False если было вызвано событие остановки
        """
        return not self.stop_event.wait(seconds)

def create_station_workers(
    config: Dict[str, Any],
    event_counter: Dict[str, int],
    counter_lock: threading.Lock,
    stop_event: threading.Event
) -> list:
    """
    Создает список рабочих потоков для всех станций из конфигурации.
    
    Args:
        config: Конфигурация приложения
        event_counter: Словарь с глобальным счетчиком событий
        counter_lock: Блокировка для доступа к счетчику
        stop_event: Событие для остановки потоков
    
    Returns:
        Список объектов StationWorker
    """
    workers = []
    
    for station_config in config['stations']:
        station = Station(
            id=station_config['id'],
            gps_coords=station_config['gps_coords']
        )
        
        worker = StationWorker(
            station=station,
            config=config,
            event_counter=event_counter,
            counter_lock=counter_lock,
            stop_event=stop_event
        )
        
        workers.append(worker)
    
    return workers
