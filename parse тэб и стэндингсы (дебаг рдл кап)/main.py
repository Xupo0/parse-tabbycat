import requests
from bs4 import BeautifulSoup
import re
import urllib3
import codecs
import json

# Отключаем предупреждения о небезопасных запросах
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# URL страницы с командным табом Tabbycat
# Пользователь может указать URL, который заканчивается на /team/ или /current-standings/
url = input("Введите URL страницы: ").strip()

# Определяем тип URL (командный таб или положение команд)
is_team_tab = "/team/" in url
is_standings = "/current-standings/" in url

if not (is_team_tab or is_standings):
    print("Предупреждение: URL не содержит /team/ или /current-standings/. Попытаемся обработать как командный таб.")
    is_team_tab = True

# Получаем HTML страницу с отключенной проверкой SSL
response = requests.get(url, verify=False)
response.raise_for_status()
html = response.text
with open("pagePractice.html", "w", encoding="utf-8") as f:
    f.write(html)


# HTML получен успешно
print(f"HTML страница успешно загружена. Определен тип: {'командный таб' if is_team_tab else 'положение команд'}")

# Ищем JSON данные в HTML
json_pattern = r'"data":\s*(\[\[.*?\]\])'
json_match = re.search(json_pattern, html, re.DOTALL)

if not json_match:
    raise RuntimeError("Не найдены данные в JSON формате на странице.")

try:
    # Извлекаем JSON данные
    json_data_str = json_match.group(1)
    # Очищаем JSON строку от HTML entities
    json_data_str = json_data_str.replace('\\u', '\\u')
    data = json.loads(json_data_str)
except Exception as e:
    print(f"Ошибка при парсинге JSON: {e}")
    raise RuntimeError("Не удалось распарсить JSON данные.")

print(f"Найдено строк данных: {len(data)}")

# Функция для преобразования порядковых числительных в простые числа
def convert_ordinal_to_number(ordinal):
    if ordinal == "1st":
        return "1"
    elif ordinal == "2nd":
        return "2"
    elif ordinal == "3rd":
        return "3"
    elif ordinal == "4th":
        return "4"
    else:
        return ordinal

# Функция для расчета баллов по месту
def calculate_points(place):
    if place == "1" or place == "1st":
        return 3
    elif place == "2" or place == "2nd":
        return 2
    elif place == "3" or place == "3rd":
        return 1
    elif place == "4" or place == "4th":
        return 0
    else:
        return 0

# Функция для декодирования Unicode escape-последовательностей
def decode_unicode_string(text):
    try:
        # Пытаемся декодировать как unicode_escape
        if '\\u' in text:
            return codecs.decode(text, 'unicode_escape')
        else:
            return text
    except:
        return text

results = []

for row in data:
    if len(row) < 5:  # Пропускаем строки без достаточных данных
        continue
    
    # Извлекаем название команды (обычно второй элемент)
    team_name = ""
    team_index = 1  # По умолчанию название команды во втором элементе (индекс 1)
    
    # Для страницы положения команд, название команды может быть в первом элементе
    if is_standings and len(row) > 0 and isinstance(row[0], dict) and 'text' in row[0]:
        team_index = 0
    
    if len(row) > team_index and isinstance(row[team_index], dict) and 'text' in row[team_index]:
        team_name = decode_unicode_string(row[team_index]['text'])
    
    if not team_name:
        continue
    
    # Определяем количество раундов динамически
    rounds = []
    total_points = 0
    
    # Начальный индекс для поиска результатов раундов
    start_index = team_index + 1
    
    # Для страницы положения команд, может быть дополнительная информация между названием команды и результатами
    if is_standings:
        # Пропускаем элементы, которые не являются результатами раундов
        # Обычно это могут быть общие баллы, место в таблице и т.д.
        for i in range(start_index, min(start_index + 3, len(row))):
            if isinstance(row[i], dict) and 'text' in row[i] and not ('popover' in row[i] and 'icon' in row[i]):
                start_index = i + 1
    
    # Ищем элементы, которые содержат результаты раундов
    for i in range(start_index, len(row)):
        if isinstance(row[i], dict) and 'text' in row[i] and 'popover' in row[i] and 'icon' in row[i]:
            round_text = row[i]['text']
            # Проверяем, не является ли это прочерком (команда не играла в этом раунде)
            if round_text in ['—', '–', '-', '\u2014', '\u2013']:
                # Если это прочерк, добавляем его в список результатов
                rounds.append('-')
            else:
                # Преобразуем в простое число
                round_number = convert_ordinal_to_number(round_text)
                rounds.append(round_number)
                # Добавляем баллы
                total_points += calculate_points(round_number)
        # Если встретили элемент, который не похож на результат раунда, прекращаем поиск
        elif i > start_index and not (isinstance(row[i-1], dict) and 'popover' in row[i-1] and 'icon' in row[i-1]):
            break
    
    # Проверяем, есть ли пропущенные раунды
    # Предполагаем, что должно быть 5 раундов
    expected_rounds = 5
    if len(rounds) < expected_rounds:
        # Добавляем прочерки для пропущенных раундов
        for _ in range(expected_rounds - len(rounds)):
            rounds.append('-')
    
    # Формируем строку результата
    result_line = f'"{team_name}" ({total_points}) ({",".join(rounds)})'
    results.append(result_line)

# Записываем результат в файл result.txt
with open("result.txt", "w", encoding="utf-8", errors="ignore") as f:
    for line in results:
        try:
            # Очищаем строку от проблемных символов, но сохраняем кириллицу
            safe_line = line
            # Удаляем только действительно проблемные символы (surrogate pairs)
            safe_line = ''.join(char for char in line if ord(char) < 65536)
            f.write(safe_line + "\n")
        except Exception as e:
            print(f"Ошибка при записи строки: {e}")
            # Пытаемся записать строку без проблемных символов
            try:
                safe_line = ''.join(char for char in line if ord(char) < 65536)
                f.write(safe_line + "\n")
            except:
                f.write(f"Ошибка кодировки в строке: {line[:50]}...\n")

print(f"Успешно обработано {len(results)} команд")
print("Результат сохранен в result.txt")