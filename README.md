# Генератор имитационных шумовых событий

Генератор для тестирования интеграции с системой мониторинга "Сигма". Программа имитирует шумовые события от нескольких станций и отправляет их в API системы.


## 📋 Функциональность

- **Демон-режим**: Бесконечная генерация событий от 3 станций с настраиваемыми интервалами (станции можно добавить в конфиге)
- **Многопоточность**: Каждая станция работает независимо в своем потоке
- **Реалистичная имитация**:
  - Гиперболическое распределение длительности событий (короткие события вероятнее)
  - Три типа спектров: octave, 1/3 octave, brainwave
  - Генерация превышений шума с настраиваемым порогом (напрмиер 13 dB)
- **Graceful shutdown**: Корректное завершение всех потоков по Ctrl+C
- **Подробное логирование**: Все события и ошибки записываются в файл и консоль

## 🚀 Быстрый старт

### Требования

- Python 3.8 или выше
- pip (менеджер пакетов Python)

### Установка

1. Клонируйте репозиторий:
```bash
git clone <repository-url>
cd noise_simulator
```

2. Создайте и активируйте виртуальное окружение:
```bash
python -m venv venv
source venv/bin/activate
```

3. Установите зависимости:
```bash
pip install -r requirements.txt
```

### Настройка

При необходимости отредактируйте файл `config.yaml`:

```yaml
api:
  endpoint: "http://your-api-server:8967/api/v1/sources/your-source-id/events/"
  source_id: "your-source-id"
  timeout_seconds: 10

stations:
  - id: "test_station_1"
    gps_coords: "54.84327,83.089945"
  - id: "test_station_2"
    gps_coords: "54.851481,83.102481"
  - id: "test_station_3"
    gps_coords: "54.857924,83.111078"

channels: ["CH0", "CH1", "CH2", "CH3", "CH4", "CH5"]

generation:
  min_interval_seconds: 120   # Минимальный интервал между событиями
  max_interval_seconds: 480   # Максимальный интервал между событиями
  min_duration_seconds: 1
  max_duration_seconds: 10
  # Гиперболическое распределение: более короткие события вероятнее
  duration_distribution: "hyperbolic"

threshold_db: 13.0
noise_range: [0.0, 15.0]

logging:
  file: "simulator.log"  # Имя файла лога (создается в папке logs/)
  level: "INFO"          # DEBUG, INFO, WARNING, ERROR
```

## 🏃‍♂️ Запуск

### Демон-режим (основной)

```bash
python simulator.py
```

Программа запустит по одному потоку на каждую станцию и будет генерировать события с заданными интервалами. Для остановки нажмите `Ctrl+C`.

Пример вывода:
```
2026-03-31 00:28:36,826 - __main__ - INFO - Starting Noise Event Simulator
2026-03-31 00:28:36,828 - station_worker - INFO - Station test_station_1 started at 54.84327,83.089945
2026-03-31 00:30:05,100 - station_worker - INFO - Event sent: id=1, station=test_station_2, channel=CH0, type=begin, spectre=octave, status=201
2026-03-31 00:30:06,975 - station_worker - INFO - Event sent: id=1, station=test_station_2, channel=CH0, type=end, spectre=octave, duration=1.6s, exceedances=3, status=201
```

### Режим однократной генерации (в разработке)

```bash
# Случайная станция, случайные параметры
python simulator.py --once

# Указать станцию, спектр и длительность
python simulator.py --once --station test_station_1 --spectre octave --duration 5
```

**Параметры:**
- `--once` - обязательный флаг для однократного режима
- `--station` - ID станции (по умолчанию случайная)
- `--spectre` - тип спектра: octave, 1/3 octave, brainwave (по умолчанию случайный)
- `--duration` - длительность события в секундах (по умолчанию случайная 1-10)

## 📁 Структура проекта

```
noise_simulator/
├── simulator.py           # Главный скрипт
├── config.yaml            # Конфигурационный файл
├── config_loader.py       # Загрузка конфигурации
├── models.py              # Модели данных и генерация
├── api_client.py          # HTTP-клиент для API
├── station_worker.py      # Многопоточная работа станций
├── requirements.txt       # Зависимости
├── README.md              # Документация
└── logs/                  # Директория с логами (создается автоматически)
    └── simulator.log      # Файл логов
```

## 📊 Формат событий

### Begin событие
```json
{
  "msg": {
    "description": "Превышение допустимого уровня шума (имитация)",
    "timestamp": "2026-03-30T12:16:30Z",
    "payload": {
      "event": "begin_noise_event",
      "event_id": 12345,
      "spectre": "octave",
      "source": {
        "gps_coords": "54.84327,83.089945",
        "gps_time": "2026-03-30T12:16:30Z",
        "station_id": "test_station_1",
        "channel_id": "CH2"
      }
    }
  }
}
```

### End событие
```json
{
  "msg": {
    "description": "Превышение допустимого уровня шума (имитация)",
    "timestamp": "2026-03-30T12:16:35Z",
    "payload": {
      "event": "end_noise_event",
      "event_id": 12345,
      "spectre": "octave",
      "source": {
        "gps_coords": "54.84327,83.089945",
        "gps_time": "2026-03-30T12:16:35Z",
        "station_id": "test_station_1",
        "channel_id": "CH2"
      },
      "info": [
        {
          "diapason": [45, 90],
          "min": 10.4,
          "max": 15.6,
          "avg": 12.1,
          "threshold": 13.0
        }
      ]
    }
  }
}
```

## 📝 Логирование

Логи пишутся в два места:
- **Консоль** - для оперативного мониторинга
- **Файл** `logs/simulator.log` - с ротацией (10 MB, 5 бэкапов)

Уровни логирования:
- `INFO` - успешные отправки, старт/остановка станций
- `ERROR` - ошибки отправки, проблемы с API
- `DEBUG` - детальная отладка (включите в config.yaml)

Пример записи:
```
2026-03-31 00:30:05,100 - station_worker - INFO - Event sent: id=1, station=test_station_2, channel=CH0, type=begin, spectre=octave, status=201
```

## ⚙️ Конфигурация

### Основные параметры

| Параметр | Описание | Пример |
|----------|----------|--------|
| `generation.min_interval_seconds` | Минимальный интервал между событиями | 120 (2 минуты) |
| `generation.max_interval_seconds` | Максимальный интервал между событиями | 480 (8 минут) |
| `generation.min_duration_seconds` | Минимальная длительность события | 1 |
| `generation.max_duration_seconds` | Максимальная длительность события | 10 |
| `threshold_db` | Порог превышения шума | 13.0 |
| `noise_range` | Диапазон генерируемых значений | [0.0, 15.0] |

### Спектры и диапазоны

1. **Octave** - 8 диапазонов от 45 до 11200 Гц
2. **1/3 octave** - 38 диапазонов от 1.79 до 11200 Гц  
3. **Brainwave** - 5 диапазонов от 0.5 до 100 Гц

## 🔧 Разработка и тестирование

### Запуск тестов отдельных модулей

```bash
# Тестирование загрузки конфигурации
python config_loader.py

# Тестирование генерации данных
python models.py

# Тестирование API клиента
python api_client.py

# Запуск демона с отладочным логированием
# (измените level на DEBUG в config.yaml)
```
