import random
import math
from collections import deque

# параметри моделі
ARRIVAL_MIN = 5
ARRIVAL_MAX = 13
TRANSMISSION_MIN = 4
TRANSMISSION_MAX = 10
FAILURE_MIN = 165
FAILURE_MAX = 235
SWITCH_TIME = 2
RECOVERY_MIN = 16
RECOVERY_MAX = 30

SIMULATION_TIME = 10000

# генератор рівномірного розподілу
def uniform(a, b):
    return a + random.random() * (b - a)

def gen_arrival_interval():
    return uniform(ARRIVAL_MIN, ARRIVAL_MAX)

def gen_transmission_time():
    return uniform(TRANSMISSION_MIN, TRANSMISSION_MAX)

def gen_failure_interval():
    return uniform(FAILURE_MIN, FAILURE_MAX)

def gen_recovery_time():
    return uniform(RECOVERY_MIN, RECOVERY_MAX)


# типи подій
EVENT_ARRIVAL = 1
EVENT_END_TRANSMISSION = 2
EVENT_FAILURE = 3
EVENT_ACTIVATE_BACKUP = 4
EVENT_RECOVERY = 5

EVENT_NAMES = {
    EVENT_ARRIVAL: "ПРИБУТТЯ",
    EVENT_END_TRANSMISSION: "КІНЕЦЬ_ПЕРЕДАЧІ",
    EVENT_FAILURE: "ЗБІЙ",
    EVENT_ACTIVATE_BACKUP: "АКТИВАЦІЯ_РЕЗЕРВУ",
    EVENT_RECOVERY: "ВІДНОВЛЕННЯ"
}


class Message:
    _counter = 0

    def __init__(self, arrival_time):
        Message._counter += 1
        self.id = Message._counter
        self.arrival_time = arrival_time
        self.start_transmission = None
        self.end_transmission = None
        self.interrupted = False
        self.transmitted_via_backup = False

    def get_total_time(self):
        if self.end_transmission is not None:
            return self.end_transmission - self.arrival_time
        return None

    @classmethod
    def reset_counter(cls):
        cls._counter = 0


class EventCalendar:
    def __init__(self):
        self.events = []

    def schedule(self, time, event_type, data=None):
        event = (time, event_type, data)
        # вставка з сортуванням за часом
        inserted = False
        for i, e in enumerate(self.events):
            if time < e[0]:
                self.events.insert(i, event)
                inserted = True
                break
        if not inserted:
            self.events.append(event)

    def get_next(self):
        if self.events:
            return self.events.pop(0)
        return None

    def cancel(self, event_type):
        self.events = [e for e in self.events if e[1] != event_type]

    def is_empty(self):
        return len(self.events) == 0


class DataTransmissionSimulation:
    def __init__(self, simulation_time=SIMULATION_TIME, seed=None):
        self.simulation_time = simulation_time
        if seed is not None:
            random.seed(seed)
        self.reset()

    def reset(self):
        Message.reset_counter()
        self.current_time = 0

        # стан каналів
        self.main_channel_working = True
        self.main_channel_busy = False
        self.backup_channel_active = False
        self.backup_channel_busy = False

        self.queue = deque()
        self.current_message = None
        self.calendar = EventCalendar()

        # статистика
        self.stats = {
            'total_messages': 0,
            'transmitted_messages': 0,
            'interrupted_messages': 0,
            'failures_count': 0,
            'backup_channel_time': 0,
            'main_channel_time': 0,
            'transmission_times': [],
            'queue_lengths': [],
            'messages_during_failure': 0,
        }

        self.backup_start_time = None
        self.main_start_time = 0

    def run(self, verbose=False):
        self.reset()

        # початкові події
        self.calendar.schedule(gen_arrival_interval(), EVENT_ARRIVAL)
        self.calendar.schedule(gen_failure_interval(), EVENT_FAILURE)

        while not self.calendar.is_empty():
            event = self.calendar.get_next()
            event_time, event_type, event_data = event

            if event_time > self.simulation_time:
                break

            self.current_time = event_time

            if verbose:
                print(f"t={self.current_time:.2f}: {EVENT_NAMES[event_type]}", end="")

            if event_type == EVENT_ARRIVAL:
                self._handle_arrival(verbose)
            elif event_type == EVENT_END_TRANSMISSION:
                self._handle_end_transmission(event_data, verbose)
            elif event_type == EVENT_FAILURE:
                self._handle_failure(verbose)
            elif event_type == EVENT_ACTIVATE_BACKUP:
                self._handle_activate_backup(event_data, verbose)
            elif event_type == EVENT_RECOVERY:
                self._handle_recovery(verbose)

            if verbose:
                print()

            self.stats['queue_lengths'].append((self.current_time, len(self.queue)))

        if self.backup_channel_active and self.backup_start_time is not None:
            self.stats['backup_channel_time'] += self.current_time - self.backup_start_time

        return self.get_results()

    def _handle_arrival(self, verbose=False):
        msg = Message(self.current_time)
        self.stats['total_messages'] += 1

        if verbose:
            print(f" [Повідомлення #{msg.id}]", end="")

        self.queue.append(msg)

        next_arrival = self.current_time + gen_arrival_interval()
        if next_arrival <= self.simulation_time:
            self.calendar.schedule(next_arrival, EVENT_ARRIVAL)

        self._try_start_transmission(verbose)

    def _try_start_transmission(self, verbose=False):
        if not self.queue:
            return

        if self.backup_channel_active:
            if not self.backup_channel_busy:
                msg = self.queue.popleft()
                msg.start_transmission = self.current_time
                msg.transmitted_via_backup = True
                self.current_message = msg
                self.backup_channel_busy = True

                transmission_time = gen_transmission_time()
                end_time = self.current_time + transmission_time
                self.calendar.schedule(end_time, EVENT_END_TRANSMISSION, msg)

                if verbose:
                    print(f" -> Початок передачі (резерв) #{msg.id}", end="")
        else:
            if self.main_channel_working and not self.main_channel_busy:
                msg = self.queue.popleft()
                msg.start_transmission = self.current_time
                self.current_message = msg
                self.main_channel_busy = True

                transmission_time = gen_transmission_time()
                end_time = self.current_time + transmission_time
                self.calendar.schedule(end_time, EVENT_END_TRANSMISSION, msg)

                if verbose:
                    print(f" -> Початок передачі (осн.) #{msg.id}", end="")

    def _handle_end_transmission(self, msg, verbose=False):
        if msg is None:
            return

        msg.end_transmission = self.current_time
        transmission_time = msg.get_total_time()
        self.stats['transmission_times'].append(transmission_time)
        self.stats['transmitted_messages'] += 1

        if verbose:
            print(f" [Повідомлення #{msg.id}, час={transmission_time:.2f}с]", end="")

        if msg.transmitted_via_backup:
            self.backup_channel_busy = False
        else:
            self.main_channel_busy = False

        self.current_message = None
        self._try_start_transmission(verbose)

    def _handle_failure(self, verbose=False):
        self.stats['failures_count'] += 1
        self.stats['main_channel_time'] += self.current_time - self.main_start_time
        self.main_channel_working = False

        interrupted_msg = None
        if self.main_channel_busy and self.current_message is not None:
            interrupted_msg = self.current_message
            interrupted_msg.interrupted = True
            self.stats['interrupted_messages'] += 1
            self.main_channel_busy = False
            self.calendar.cancel(EVENT_END_TRANSMISSION)

            if verbose:
                print(f" [Перервано #{interrupted_msg.id}]", end="")

        self.calendar.schedule(self.current_time + SWITCH_TIME,
                               EVENT_ACTIVATE_BACKUP, interrupted_msg)

        recovery_time = gen_recovery_time()
        self.calendar.schedule(self.current_time + recovery_time, EVENT_RECOVERY)

    def _handle_activate_backup(self, interrupted_msg, verbose=False):
        self.backup_channel_active = True
        self.backup_start_time = self.current_time

        if verbose:
            print(f" [Резервний канал увімкнено]", end="")

        if interrupted_msg is not None:
            interrupted_msg.start_transmission = self.current_time
            interrupted_msg.transmitted_via_backup = True
            self.current_message = interrupted_msg
            self.backup_channel_busy = True

            transmission_time = gen_transmission_time()
            end_time = self.current_time + transmission_time
            self.calendar.schedule(end_time, EVENT_END_TRANSMISSION, interrupted_msg)

            if verbose:
                print(f" -> Повторна передача #{interrupted_msg.id}", end="")
        else:
            self._try_start_transmission(verbose)

    def _handle_recovery(self, verbose=False):
        self.main_channel_working = True
        self.main_start_time = self.current_time

        if self.backup_start_time is not None:
            self.stats['backup_channel_time'] += self.current_time - self.backup_start_time

        self.backup_channel_active = False
        self.backup_start_time = None

        if verbose:
            print(f" [Основний канал відновлено]", end="")

        next_failure = self.current_time + gen_failure_interval()
        if next_failure <= self.simulation_time:
            self.calendar.schedule(next_failure, EVENT_FAILURE)

        if not self.backup_channel_busy:
            self._try_start_transmission(verbose)

    def get_results(self):
        results = {}
        results['simulation_time'] = self.current_time
        results['total_messages'] = self.stats['total_messages']
        results['transmitted_messages'] = self.stats['transmitted_messages']
        results['interrupted_messages'] = self.stats['interrupted_messages']
        results['failures_count'] = self.stats['failures_count']

        if self.current_time > 0:
            results['backup_utilization'] = self.stats['backup_channel_time'] / self.current_time
        else:
            results['backup_utilization'] = 0

        if self.current_time > 0:
            results['failure_rate'] = self.stats['failures_count'] / self.current_time
        else:
            results['failure_rate'] = 0

        times = self.stats['transmission_times']
        if times:
            results['avg_transmission_time'] = sum(times) / len(times)
            results['min_transmission_time'] = min(times)
            results['max_transmission_time'] = max(times)
            results['std_transmission_time'] = self._calc_std(times)
            results['transmission_histogram'] = self._build_histogram(times)
        else:
            results['avg_transmission_time'] = 0
            results['min_transmission_time'] = 0
            results['max_transmission_time'] = 0
            results['std_transmission_time'] = 0
            results['transmission_histogram'] = {}

        if self.stats['queue_lengths']:
            total = sum(q[1] for q in self.stats['queue_lengths'])
            results['avg_queue_length'] = total / len(self.stats['queue_lengths'])
        else:
            results['avg_queue_length'] = 0

        return results

    def _calc_std(self, values):
        if len(values) < 2:
            return 0
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / (len(values) - 1)
        return math.sqrt(variance)

    def _build_histogram(self, values, bins=10):
        if not values:
            return {}

        min_val = min(values)
        max_val = max(values)

        if min_val == max_val:
            return {f"{min_val:.1f}": len(values)}

        bin_width = (max_val - min_val) / bins
        histogram = {}

        for i in range(bins):
            bin_start = min_val + i * bin_width
            bin_end = bin_start + bin_width
            if i == bins - 1:
                count = sum(1 for v in values if bin_start <= v <= bin_end)
            else:
                count = sum(1 for v in values if bin_start <= v < bin_end)
            label = f"{bin_start:.1f}-{bin_end:.1f}"
            histogram[label] = count

        return histogram


def print_results(results):
    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТИ МОДЕЛЮВАННЯ")
    print("=" * 60)

    print("\n--- ЗАГАЛЬНА ІНФОРМАЦІЯ ---")
    print("Час моделювання:", round(results['simulation_time'], 2), "с")
    print("Всього повідомлень:", results['total_messages'])
    print("Передано:", results['transmitted_messages'])
    print("Перервано:", results['interrupted_messages'])

    print("\n--- НАДІЙНІСТЬ ---")
    print("Кількість збоїв:", results['failures_count'])
    print("Частота збоїв:", round(results['failure_rate'], 6), "збоїв/с")
    print("             ", round(results['failure_rate']*3600, 2), "збоїв/год")

    print("\n--- КАНАЛИ ---")
    print("Завантаження резерву:", round(results['backup_utilization']*100, 2), "%")

    print("\n--- ЧАС ПЕРЕДАЧІ ---")
    print("Середній:", round(results['avg_transmission_time'], 2), "с")
    print("Мін:", round(results['min_transmission_time'], 2), "с")
    print("Макс:", round(results['max_transmission_time'], 2), "с")
    print("Стд. відхилення:", round(results['std_transmission_time'], 2), "с")
    print("Сер. довжина черги:", round(results['avg_queue_length'], 2))



def print_distribution_function(results):
    print("\n--- ФУНКЦІЯ РОЗПОДІЛУ F(t) ---")
    histogram = results['transmission_histogram']
    if not histogram:
        print("Немає даних")
        return

    total = sum(histogram.values())
    cumulative = 0

    print(f"{'t (с)':<15} {'f(t)':<10} {'F(t)':<10}")
    for interval, count in histogram.items():
        upper = float(interval.split('-')[1])
        prob = count / total
        cumulative += prob
        print(f"{upper:<15.1f} {prob:<10.4f} {cumulative:<10.4f}")


def main():
    print("\n" + "=" * 60)
    print("ІМІТАЦІЙНЕ МОДЕЛЮВАННЯ")
    print("Магістраль передачі даних - Варіант 13")
    print("=" * 60)

    print("\nПараметри:")
    print(f"  Інтервал надходження: {ARRIVAL_MIN}-{ARRIVAL_MAX} с")
    print(f"  Час передачі: {TRANSMISSION_MIN}-{TRANSMISSION_MAX} с")
    print(f"  Інтервал збоїв: {FAILURE_MIN}-{FAILURE_MAX} с")
    print(f"  Час переключення: {SWITCH_TIME} с")
    print(f"  Час відновлення: {RECOVERY_MIN}-{RECOVERY_MAX} с")
    print(f"  Час симуляції: {SIMULATION_TIME} с")

    print("\nЗапуск...")
    sim = DataTransmissionSimulation(simulation_time=SIMULATION_TIME, seed=42)
    results = sim.run(verbose=False)

    print_results(results)
    print_distribution_function(results)

    # перевірка стабільності
    print("\n" + "=" * 60)
    print("ПЕРЕВІРКА (5 запусків)")
    print("=" * 60)

    backup_utils = []
    failure_rates = []
    interrupted = []

    for seed in [1, 2, 3, 4, 5]:
        sim = DataTransmissionSimulation(simulation_time=SIMULATION_TIME, seed=seed)
        res = sim.run(verbose=False)
        backup_utils.append(res['backup_utilization'] * 100)
        failure_rates.append(res['failure_rate'] * 3600)
        interrupted.append(res['interrupted_messages'])

    print(f"\nЗавантаж. резерву: {sum(backup_utils)/5:.2f}% ({min(backup_utils):.2f}% - {max(backup_utils):.2f}%)")
    print(f"Частота збоїв: {sum(failure_rates)/5:.2f} зб/год ({min(failure_rates):.2f} - {max(failure_rates):.2f})")
    print(f"Перервано: {sum(interrupted)/5:.1f} ({min(interrupted)} - {max(interrupted)})")


if __name__ == "__main__":
    main()
