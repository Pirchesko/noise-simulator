#!/usr/bin/env python3
"""
Генератор имитационных шумовых событий для системы мониторинга "Сигма"
"""

import sys
import os
import logging
import logging.handlers
import time
import threading
import signal
from typing import Dict, Any

# Импортируем наши модули
import config_loader
from models import (
    Station, generate_hyperbolic_duration, generate_info,
    create_begin_event_payload, create_end_event_payload,
    select_random_channel, select_random_spectre
)
from api_client import send_event
from station_worker import create_station_workers
from cli_handler import parse_arguments, run_single_event_mode

# Глобальные переменные для graceful shutdown
stop_event = None
workers = []

def setup_logging(config: Dict[str, Any]) -> None:
    """
    Настройка логирования в соответствии с конфигурацией.
    """
    log_config = config.get('logging', {})
    log_file = log_config.get('file', 'simulator.log')
    log_level = log_config.get('level', 'INFO')
    log_format = log_config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    
    # Если указано только имя файла, помещаем его в папку logs/
    if not os.path.dirname(log_file):
        log_dir = 'logs'
        if not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, log_file)
    else:
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
    
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    root_logger.handlers.clear()
    
    formatter = logging.Formatter(log_format)
    
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=10*1024*1024,
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(numeric_level)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)
    
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)
    
    logger = logging.getLogger(__name__)
    logger.info("Logging initialized")
    logger.info(f"Log file: {os.path.abspath(log_file)}")
    logger.info(f"Log level: {log_level}")

def signal_handler(signum, frame):
    """
    Обработчик сигналов для graceful shutdown.
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Received signal {signum}, stopping all stations...")
    if stop_event:
        stop_event.set()

def print_statistics(workers_list: list, logger: logging.Logger) -> None:
    """
    Выводит статистику работы всех станций.
    
    Args:
        workers_list: Список рабочих потоков
        logger: Логгер для вывода статистики
    """
    logger.info("=" * 60)
    logger.info("FINAL STATISTICS")
    logger.info("=" * 60)
    
    total_events = 0
    total_errors = 0
    
    for worker in workers_list:
        total_events += worker.stats['events_generated']
        total_errors += worker.stats['errors']
        logger.info(f"Station {worker.station.id}: {worker.stats['events_generated']} events, "
                   f"{worker.stats['errors']} errors")
    
    logger.info("-" * 60)
    logger.info(f"TOTAL: {total_events} events generated, {total_errors} errors")
    logger.info("=" * 60)

def test_models_module(config: Dict[str, Any], logger: logging.Logger) -> None:
    """
    Тестирование модуля models.
    """
    logger.info("=" * 40)
    logger.info("Testing models module...")
    logger.info("=" * 40)
    
    # Создаем тестовую станцию
    test_station = Station(
        id=config['stations'][0]['id'],
        gps_coords=config['stations'][0]['gps_coords']
    )
    
    # Тестируем генерацию длительности
    test_duration = generate_hyperbolic_duration(
        config['generation']['min_duration_seconds'],
        config['generation']['max_duration_seconds']
    )
    logger.info(f"✓ Hyperbolic duration: {test_duration} seconds")
    
    # Тестируем генерацию info
    test_spectre = select_random_spectre()
    test_info = generate_info(
        test_spectre,
        config['threshold_db'],
        config['noise_range']
    )
    logger.info(f"✓ Info generation for {test_spectre}: {len(test_info)} exceedances out of appropriate ranges")
    
    # Тестируем создание события
    test_channel = select_random_channel(config['channels'])
    test_event_id = 999
    
    begin_payload = create_begin_event_payload(
        test_event_id, test_station, test_spectre, test_channel
    )
    logger.info(f"✓ Begin event payload created (event_id={test_event_id})")
    
    end_payload = create_end_event_payload(
        test_event_id, test_station, test_spectre, test_channel, test_info
    )
    logger.info(f"✓ End event payload created with {len(test_info)} exceedances")
    
    logger.info("✓ Models module test passed\n")

def test_api_client(config: Dict[str, Any], logger: logging.Logger) -> None:
    """
    Тестирование отправки реального события в API.
    """
    logger.info("=" * 40)
    logger.info("Testing API client module...")
    logger.info("=" * 40)
    
    # Создаем тестовую станцию
    test_station = Station(
        id=config['stations'][0]['id'],
        gps_coords=config['stations'][0]['gps_coords']
    )
    
    # Генерируем тестовые данные
    test_spectre = select_random_spectre()
    test_channel = select_random_channel(config['channels'])
    test_event_id = 1000  # Используем другой ID для теста API
    
    logger.info(f"Test event parameters:")
    logger.info(f"  Station: {test_station.id} ({test_station.gps_coords})")
    logger.info(f"  Spectre: {test_spectre}")
    logger.info(f"  Channel: {test_channel}")
    logger.info(f"  Event ID: {test_event_id}")
    
    # Создаем и отправляем begin событие
    logger.info("\n→ Sending BEGIN event...")
    begin_payload = create_begin_event_payload(
        test_event_id, test_station, test_spectre, test_channel
    )
    
    success, status_code, response = send_event(
        begin_payload,
        config['api']['endpoint'],
        config['api']['timeout_seconds']
    )
    
    if not success:
        logger.error(f"✗ BEGIN event failed: status={status_code}, response={response}")
        logger.info("API client test failed")
        return
    
    logger.info(f"✓ BEGIN event sent successfully: status={status_code}")
    
    # Генерируем info и ждем длительность события
    test_info = generate_info(
        test_spectre,
        config['threshold_db'],
        config['noise_range']
    )
    
    test_duration = generate_hyperbolic_duration(
        config['generation']['min_duration_seconds'],
        config['generation']['max_duration_seconds']
    )
    logger.info(f"  Simulating event duration: {test_duration} seconds...")
    time.sleep(test_duration)
    
    # Создаем и отправляем end событие
    logger.info("\n→ Sending END event...")
    end_payload = create_end_event_payload(
        test_event_id, test_station, test_spectre, test_channel, test_info
    )
    
    success, status_code, response = send_event(
        end_payload,
        config['api']['endpoint'],
        config['api']['timeout_seconds']
    )
    
    if success:
        logger.info(f"✓ END event sent successfully: status={status_code}")
        logger.info(f"  Exceedances: {len(test_info)} ranges exceeded threshold")
        logger.info("✓ API client test passed\n")
    else:
        logger.error(f"✗ END event failed: status={status_code}, response={response}")
        logger.info("API client test failed")

def main():
    """Главная функция программы"""
    global stop_event, workers

    try:
        # 1. Загружаем и валидируем конфигурацию
        config = config_loader.load_config()
        config_loader.validate_config(config)
        
        # 2. Настраиваем логирование
        setup_logging(config)
        logger = logging.getLogger(__name__)
        
        # 3. Выводим информацию о запуске
        logger.info("=" * 60)
        logger.info("Starting Noise Event Simulator")
        logger.info("=" * 60)
        logger.info("Configuration loaded and validated successfully")
        logger.info(f"API endpoint: {config['api']['endpoint']}")
        logger.info(f"Number of stations: {len(config['stations'])}")
        logger.info(f"Stations: {[station['id'] for station in config['stations']]}")
        logger.info(f"Channels: {config['channels']}")
        logger.info(f"Generation interval: {config['generation']['min_interval_seconds']}-{config['generation']['max_interval_seconds']} seconds")
        logger.info(f"Event duration: {config['generation']['min_duration_seconds']}-{config['generation']['max_duration_seconds']} seconds")
        logger.info(f"Threshold: {config['threshold_db']} dB")
        logger.info("")
        
        # # 4. Запускаем тесты
        # logger.info("RUNNING TESTS")
        # logger.info("=" * 60)
        
        # # Тест 1: Модуль models (проверка генерации данных)
        # test_models_module(config, logger)
        
        # # Тест 2: API клиент (реальная отправка)
        # test_api_client(config, logger)
        
        # # 5. Завершаем программу
        # logger.info("=" * 60)
        # logger.info("All tests completed successfully")
        # logger.info("Simulator is ready for production use")
        # logger.info("=" * 60)

        # 4. Настраиваем обработку сигналов
        stop_event = threading.Event()
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # 5. Создаем глобальный счетчик событий (thread-safe)
        event_counter = {'value': 0}
        counter_lock = threading.Lock()
        
        # 6. Создаем рабочие потоки для всех станций
        workers = create_station_workers(config, event_counter, counter_lock, stop_event)
        
        # 7. Запускаем все потоки
        logger.info("Starting station threads...")
        for worker in workers:
            worker.start()
            logger.info(f"Started thread for station: {worker.station.id}")
        
        logger.info("")
        logger.info("All stations are running. Press Ctrl+C to stop...")
        logger.info("")
        
        # 8. Ожидаем завершения всех потоков
        for worker in workers:
            worker.join()
        
        # 9. Выводим статистику
        print_statistics(workers, logger)
        
        logger.info("Simulator stopped gracefully")
        
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        # Это уже обработано signal_handler, но на всякий случай
        logger = logging.getLogger(__name__)
        logger.info("Keyboard interrupt received, stopping...")
        if stop_event:
            stop_event.set()
    except Exception as e:
        if 'logger' in locals():
            logger.error(f"Fatal error: {e}", exc_info=True)
        else:
            print(f"FATAL ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    
    return 0

if __name__ == "__main__":
    sys.exit(main())