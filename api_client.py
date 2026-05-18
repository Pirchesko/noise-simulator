#!/usr/bin/env python3
"""
Модуль для отправки событий в API системы мониторинга "Сигма"
"""

import requests
import logging
from typing import Dict, Any, Tuple, Optional
from requests.exceptions import RequestException, Timeout, ConnectionError

logger = logging.getLogger(__name__)

def send_event(
    payload: Dict[str, Any],
    endpoint: str,
    timeout: int = 10
) -> Tuple[bool, Optional[int], Optional[str]]:
    """
    Отправляет событие в API.
    
    Args:
        payload: JSON-данные события
        endpoint: URL эндпоинта API
        timeout: Таймаут запроса в секундах
    
    Returns:
        Кортеж (success, status_code, response_text)
        - success: True если отправка успешна (статус 2xx)
        - status_code: HTTP статус код (или None при ошибке)
        - response_text: Текст ответа (или None)
    """
    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json'
    }
    
    try:
        logger.debug(f"Sending request to {endpoint}")
        logger.debug(f"Payload: {payload}")
        
        response = requests.post(
            endpoint,
            json=payload,
            headers=headers,
            timeout=timeout
        )
        
        # Логируем результат
        status_code = response.status_code
        response_text = response.text[:500]  # Ограничиваем длину лога
        
        if 200 <= status_code < 300:
            logger.info(f"Event sent successfully: status={status_code}")
            logger.debug(f"Response: {response_text}")
            return True, status_code, response_text
        else:
            # Ошибки 4xx, 5xx
            logger.error(f"Event send failed: status={status_code}, response={response_text}")
            
            # Особое логирование для 422 (ошибка валидации)
            if status_code == 422:
                logger.error(f"Validation error details: {response_text}")
            
            return False, status_code, response_text
            
    except Timeout as e:
        logger.error(f"Request timeout: {e}")
        return False, None, str(e)
        
    except ConnectionError as e:
        logger.error(f"Connection error: {e}")
        return False, None, str(e)
        
    except RequestException as e:
        logger.error(f"Request failed: {e}")
        return False, None, str(e)
        
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return False, None, str(e)

def send_begin_event(
    event_id: int,
    station_id: str,
    gps_coords: str,
    spectre_type: str,
    channel_id: str,
    endpoint: str,
    timeout: int = 10
) -> Tuple[bool, Optional[int], Optional[str]]:
    """
    Удобная функция для отправки begin_noise_event.
    
    Args:
        event_id: ID события
        station_id: ID станции
        gps_coords: GPS координаты
        spectre_type: Тип спектра
        channel_id: ID канала
        endpoint: URL эндпоинта API
        timeout: Таймаут запроса
    
    Returns:
        Результат отправки (success, status_code, response_text)
    """
    from models import create_begin_event_payload, Station
    
    # Создаем временный объект станции
    station = Station(id=station_id, gps_coords=gps_coords)
    
    # Создаем payload
    payload = create_begin_event_payload(
        event_id=event_id,
        station=station,
        spectre_type=spectre_type,
        channel_id=channel_id
    )
    
    # Отправляем
    return send_event(payload, endpoint, timeout)

def send_end_event(
    event_id: int,
    station_id: str,
    gps_coords: str,
    spectre_type: str,
    channel_id: str,
    info_data: list,
    endpoint: str,
    timeout: int = 10
) -> Tuple[bool, Optional[int], Optional[str]]:
    """
    Удобная функция для отправки end_noise_event.
    
    Args:
        event_id: ID события
        station_id: ID станции
        gps_coords: GPS координаты
        spectre_type: Тип спектра
        channel_id: ID канала
        info_data: Список превышений
        endpoint: URL эндпоинта API
        timeout: Таймаут запроса
    
    Returns:
        Результат отправки (success, status_code, response_text)
    """
    from models import create_end_event_payload, Station
    
    # Создаем временный объект станции
    station = Station(id=station_id, gps_coords=gps_coords)
    
    # Создаем payload
    payload = create_end_event_payload(
        event_id=event_id,
        station=station,
        spectre_type=spectre_type,
        channel_id=channel_id,
        info_data=info_data
    )
    
    # Отправляем
    return send_event(payload, endpoint, timeout)

# Функции для тестирования
if __name__ == "__main__":
    print("Testing api_client.py...")
    print("-" * 50)
    
    # Настройка тестового логгера
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Тестовые данные
    test_endpoint = "http://109.202.1.153:8967/api/v1/sources/29a5973b-d58c-496a-a1ce-3531590b34f0/events/"
    
    print("Testing send_event function...")
    print("This will send a real request to the API")
    print("Press Ctrl+C to cancel...")
    
    try:
        # Создаем тестовый payload
        test_payload = {
            "msg": {
                "description": "Тестовое событие (имитация)",
                "timestamp": "2026-03-31T00:00:00Z",
                "payload": {
                    "event": "test_event",
                    "event_id": 99999,
                    "source": {
                        "station_id": "test_station_1",
                        "channel_id": "CH0"
                    }
                }
            }
        }
        
        success, status_code, response = send_event(
            test_payload,
            test_endpoint,
            timeout=5
        )
        
        if success:
            print(f"✓ Test event sent successfully: status={status_code}")
        else:
            print(f"✗ Test event failed: status={status_code}, response={response}")
            
    except KeyboardInterrupt:
        print("\nTest cancelled by user")
    except Exception as e:
        print(f"✗ Error: {e}")
    
    print("\nTest completed!")