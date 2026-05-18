#!/usr/bin/env python3
"""
Модуль для загрузки и валидации конфигурации из YAML-файла
"""

import os
import yaml
import sys
from typing import Dict, Any

def load_config(config_path: str = "config.yaml") -> Dict[str, Any]:
    """
    Загружает конфигурацию из YAML-файла.
    
    Args:
        config_path: Путь к файлу конфигурации
    
    Returns:
        Словарь с конфигурацией
    
    Raises:
        FileNotFoundError: Если файл конфигурации не найден
        yaml.YAMLError: Если файл содержит некорректный YAML
    """
    # Проверяем существование файла
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    # Загружаем и парсим YAML
    try:
        with open(config_path, 'r', encoding='utf-8') as file:
            config = yaml.safe_load(file)
        
        # Проверяем, что конфигурация не пустая
        if not config:
            raise ValueError("Config file is empty")
        
        return config
    
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Error parsing YAML file: {e}")
    except Exception as e:
        raise Exception(f"Error loading config: {e}")

def validate_config(config: Dict[str, Any]) -> bool:
    """
    Базовая валидация конфигурации.
    
    Args:
        config: Словарь с конфигурацией
    
    Returns:
        True если конфигурация валидна
    
    Raises:
        ValueError: Если конфигурация некорректна
    """
    required_sections = ['api', 'stations', 'channels', 'generation', 'threshold_db', 'logging']
    
    # Проверяем наличие всех обязательных секций
    for section in required_sections:
        if section not in config:
            raise ValueError(f"Missing required section in config: {section}")
    
    # Проверяем наличие обязательных полей в секции api
    api_required = ['endpoint', 'source_id', 'timeout_seconds']
    for field in api_required:
        if field not in config['api']:
            raise ValueError(f"Missing required field in api section: {field}")
    
    # Проверяем, что есть хотя бы одна станция
    if not config['stations'] or len(config['stations']) == 0:
        raise ValueError("At least one station is required in config")
    
    # Проверяем наличие обязательных полей в секции generation
    gen_required = ['min_interval_seconds', 'max_interval_seconds', 
                    'min_duration_seconds', 'max_duration_seconds']
    for field in gen_required:
        if field not in config['generation']:
            raise ValueError(f"Missing required field in generation section: {field}")
    
    return True

# Если файл запущен напрямую, тестируем загрузку
if __name__ == "__main__":
    try:
        config = load_config()
        print("Config loaded successfully:")
        print(f"API endpoint: {config['api']['endpoint']}")
        print(f"Stations count: {len(config['stations'])}")
        print(f"Channels: {config['channels']}")
        print(f"Generation intervals: {config['generation']['min_interval_seconds']}-{config['generation']['max_interval_seconds']} seconds")
        
        if validate_config(config):
            print("✓ Config validation passed")
        
    except Exception as e:
        print(f"✗ Error: {e}")
        sys.exit(1)
