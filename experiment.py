# Факторний експеримент 2^3
# Курсовий проект - Варіант 13

import random
import math
from collections import deque

# базові параметри
DEFAULT_PARAMS = {
    'arrival_min': 5,
    'arrival_max': 13,
    'transmission_min': 4,
    'transmission_max': 10,
    'failure_min': 165,
    'failure_max': 235,
    'switch_time': 2,
    'recovery_min': 16,
    'recovery_max': 30,
    'simulation_time': 10000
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


class ParameterizedSimulation:
    EVENT_ARRIVAL = 1
    EVENT_END_TRANSMISSION = 2
    EVENT_FAILURE = 3
    EVENT_ACTIVATE_BACKUP = 4
    EVENT_RECOVERY = 5

    def __init__(self, params=None, seed=None):
        self.params = params if params else DEFAULT_PARAMS.copy()
        if seed is not None:
            random.seed(seed)
        self.reset()

    def reset(self):
        Message.reset_counter()
        self.current_time = 0
        self.main_channel_working = True
        self.main_channel_busy = False
        self.backup_channel_active = False
        self.backup_channel_busy = False
        self.queue = deque()
        self.current_message = None
        self.calendar = EventCalendar()

        self.stats = {
            'total_messages': 0,
            'transmitted_messages': 0,
            'interrupted_messages': 0,
            'failures_count': 0,
            'backup_channel_time': 0,
            'transmission_times': [],
        }
        self.backup_start_time = None

    def uniform(self, a, b):
        return a + random.random() * (b - a)

    def gen_arrival_interval(self):
        return self.uniform(self.params['arrival_min'], self.params['arrival_max'])

    def gen_transmission_time(self):
        return self.uniform(self.params['transmission_min'], self.params['transmission_max'])

    def gen_failure_interval(self):
        return self.uniform(self.params['failure_min'], self.params['failure_max'])

    def gen_recovery_time(self):
        return self.uniform(self.params['recovery_min'], self.params['recovery_max'])

    def run(self):
        self.reset()

        self.calendar.schedule(self.gen_arrival_interval(), self.EVENT_ARRIVAL)
        self.calendar.schedule(self.gen_failure_interval(), self.EVENT_FAILURE)

        while not self.calendar.is_empty():
            event = self.calendar.get_next()
            event_time, event_type, event_data = event

            if event_time > self.params['simulation_time']:
                break

            self.current_time = event_time

            if event_type == self.EVENT_ARRIVAL:
                self._handle_arrival()
            elif event_type == self.EVENT_END_TRANSMISSION:
                self._handle_end_transmission(event_data)
            elif event_type == self.EVENT_FAILURE:
                self._handle_failure()
            elif event_type == self.EVENT_ACTIVATE_BACKUP:
                self._handle_activate_backup(event_data)
            elif event_type == self.EVENT_RECOVERY:
                self._handle_recovery()

        if self.backup_channel_active and self.backup_start_time is not None:
            self.stats['backup_channel_time'] += self.current_time - self.backup_start_time

        return self.get_results()

    def _handle_arrival(self):
        msg = Message(self.current_time)
        self.stats['total_messages'] += 1
        self.queue.append(msg)

        next_arrival = self.current_time + self.gen_arrival_interval()
        if next_arrival <= self.params['simulation_time']:
            self.calendar.schedule(next_arrival, self.EVENT_ARRIVAL)

        self._try_start_transmission()

    def _try_start_transmission(self):
        if not self.queue:
            return

        if self.backup_channel_active:
            if not self.backup_channel_busy:
                msg = self.queue.popleft()
                msg.start_transmission = self.current_time
                msg.transmitted_via_backup = True
                self.current_message = msg
                self.backup_channel_busy = True

                trans_time = self.gen_transmission_time()
                self.calendar.schedule(self.current_time + trans_time,
                                       self.EVENT_END_TRANSMISSION, msg)
        else:
            if self.main_channel_working and not self.main_channel_busy:
                msg = self.queue.popleft()
                msg.start_transmission = self.current_time
                self.current_message = msg
                self.main_channel_busy = True

                trans_time = self.gen_transmission_time()
                self.calendar.schedule(self.current_time + trans_time,
                                       self.EVENT_END_TRANSMISSION, msg)

    def _handle_end_transmission(self, msg):
        if msg is None:
            return

        msg.end_transmission = self.current_time
        self.stats['transmission_times'].append(msg.get_total_time())
        self.stats['transmitted_messages'] += 1

        if msg.transmitted_via_backup:
            self.backup_channel_busy = False
        else:
            self.main_channel_busy = False

        self.current_message = None
        self._try_start_transmission()

    def _handle_failure(self):
        self.stats['failures_count'] += 1
        self.main_channel_working = False

        interrupted_msg = None
        if self.main_channel_busy and self.current_message is not None:
            interrupted_msg = self.current_message
            interrupted_msg.interrupted = True
            self.stats['interrupted_messages'] += 1
            self.main_channel_busy = False
            self.calendar.cancel(self.EVENT_END_TRANSMISSION)

        self.calendar.schedule(self.current_time + self.params['switch_time'],
                               self.EVENT_ACTIVATE_BACKUP, interrupted_msg)

        recovery = self.gen_recovery_time()
        self.calendar.schedule(self.current_time + recovery, self.EVENT_RECOVERY)

    def _handle_activate_backup(self, interrupted_msg):
        self.backup_channel_active = True
        self.backup_start_time = self.current_time

        if interrupted_msg is not None:
            interrupted_msg.start_transmission = self.current_time
            interrupted_msg.transmitted_via_backup = True
            self.current_message = interrupted_msg
            self.backup_channel_busy = True

            trans_time = self.gen_transmission_time()
            self.calendar.schedule(self.current_time + trans_time,
                                   self.EVENT_END_TRANSMISSION, interrupted_msg)
        else:
            self._try_start_transmission()

    def _handle_recovery(self):
        self.main_channel_working = True

        if self.backup_start_time is not None:
            self.stats['backup_channel_time'] += self.current_time - self.backup_start_time

        self.backup_channel_active = False
        self.backup_start_time = None

        next_fail = self.current_time + self.gen_failure_interval()
        if next_fail <= self.params['simulation_time']:
            self.calendar.schedule(next_fail, self.EVENT_FAILURE)

        if not self.backup_channel_busy:
            self._try_start_transmission()

    def get_results(self):
        res = {}
        res['simulation_time'] = self.current_time
        res['total_messages'] = self.stats['total_messages']
        res['transmitted_messages'] = self.stats['transmitted_messages']
        res['interrupted_messages'] = self.stats['interrupted_messages']
        res['failures_count'] = self.stats['failures_count']

        if self.current_time > 0:
            res['backup_utilization'] = self.stats['backup_channel_time'] / self.current_time
        else:
            res['backup_utilization'] = 0

        if self.current_time > 0:
            res['failure_rate'] = self.stats['failures_count'] / self.current_time
        else:
            res['failure_rate'] = 0

        times = self.stats['transmission_times']
        if times:
            res['avg_transmission_time'] = sum(times) / len(times)
            mean = res['avg_transmission_time']
            if len(times) > 1:
                var = sum((x - mean) ** 2 for x in times) / (len(times) - 1)
                res['std_transmission_time'] = math.sqrt(var)
            else:
                res['std_transmission_time'] = 0
        else:
            res['avg_transmission_time'] = 0
            res['std_transmission_time'] = 0

        return res


def run_factorial_experiment():
    print("\n" + "=" * 60)
    print("ФАКТОРНИЙ ЕКСПЕРИМЕНТ 2^3")
    print("=" * 60)

    # фактори
    factors = {
        'X1': {'name': 'Інтервал надходження', 'low': 8, 'high': 12},
        'X2': {'name': 'Час передачі', 'low': 5, 'high': 7},
        'X3': {'name': 'Інтервал збоїв', 'low': 150, 'high': 250}
    }

    print("\nФактори:")
    print("-" * 50)
    for k, v in factors.items():
        print(f"  {k}: {v['name']} [{v['low']} - {v['high']}]")

    print("\nВідгуки:")
    print("  Y1: Завантаження резерву (%)")
    print("  Y2: Середній час передачі (с)")
    print("  Y3: Перервані повідомлення")

    # матриця планування
    plan_matrix = [
        [-1, -1, -1],
        [+1, -1, -1],
        [-1, +1, -1],
        [+1, +1, -1],
        [-1, -1, +1],
        [+1, -1, +1],
        [-1, +1, +1],
        [+1, +1, +1],
    ]

    print("\n" + "=" * 60)
    print("МАТРИЦЯ ПЛАНУВАННЯ")
    print("=" * 60)
    print(f"{'№':<4} {'X1':<6} {'X2':<6} {'X3':<6}")
    print("-" * 25)
    for i, row in enumerate(plan_matrix):
        print(f"{i+1:<4} {row[0]:>+3}   {row[1]:>+3}   {row[2]:>+3}")

    # експерименти
    print("\n" + "=" * 60)
    print("ЕКСПЕРИМЕНТИ")
    print("=" * 60)

    n_reps = 5
    sim_time = 20000
    results_table = []

    for exp_num, row in enumerate(plan_matrix):
        x1 = factors['X1']['low'] if row[0] == -1 else factors['X1']['high']
        x2 = factors['X2']['low'] if row[1] == -1 else factors['X2']['high']
        x3 = factors['X3']['low'] if row[2] == -1 else factors['X3']['high']

        params = DEFAULT_PARAMS.copy()
        params['arrival_min'] = x1 - 2
        params['arrival_max'] = x1 + 2
        params['transmission_min'] = x2 - 1
        params['transmission_max'] = x2 + 1
        params['failure_min'] = x3 - 35
        params['failure_max'] = x3 + 35
        params['simulation_time'] = sim_time

        y1_list = []
        y2_list = []
        y3_list = []

        for rep in range(n_reps):
            sim = ParameterizedSimulation(params=params, seed=exp_num * 100 + rep)
            res = sim.run()
            y1_list.append(res['backup_utilization'] * 100)
            y2_list.append(res['avg_transmission_time'])
            y3_list.append(res['interrupted_messages'])

        y1_avg = sum(y1_list) / len(y1_list)
        y2_avg = sum(y2_list) / len(y2_list)
        y3_avg = sum(y3_list) / len(y3_list)

        results_table.append({
            'exp': exp_num + 1,
            'x1': row[0], 'x2': row[1], 'x3': row[2],
            'y1': y1_avg, 'y2': y2_avg, 'y3': y3_avg
        })

        print(f"Експ. {exp_num+1}: Y1={y1_avg:.2f}%, Y2={y2_avg:.2f}с, Y3={y3_avg:.1f}")

    # результати
    print("\n" + "=" * 60)
    print("РЕЗУЛЬТАТИ")
    print("=" * 60)
    print(f"{'№':<4} {'X1':<5} {'X2':<5} {'X3':<5} {'Y1(%)':<10} {'Y2(с)':<10} {'Y3':<8}")
    print("-" * 55)
    for r in results_table:
        print(f"{r['exp']:<4} {r['x1']:>+3}  {r['x2']:>+3}  {r['x3']:>+3}  {r['y1']:<10.2f} {r['y2']:<10.2f} {r['y3']:<8.1f}")

    # регресія
    print("\n" + "=" * 60)
    print("РЕГРЕСІЙНИЙ АНАЛІЗ")
    print("=" * 60)

    for y_name, y_key in [('Y1 (завантаж. резерву)', 'y1'),
                          ('Y2 (сер. час)', 'y2'),
                          ('Y3 (перервані)', 'y3')]:
        print(f"\n{y_name}:")
        print("-" * 40)

        n = len(results_table)
        y_vals = [r[y_key] for r in results_table]

        b0 = sum(y_vals) / n
        b1 = sum(r['x1'] * r[y_key] for r in results_table) / n
        b2 = sum(r['x2'] * r[y_key] for r in results_table) / n
        b3 = sum(r['x3'] * r[y_key] for r in results_table) / n
        b12 = sum(r['x1'] * r['x2'] * r[y_key] for r in results_table) / n
        b13 = sum(r['x1'] * r['x3'] * r[y_key] for r in results_table) / n
        b23 = sum(r['x2'] * r['x3'] * r[y_key] for r in results_table) / n
        b123 = sum(r['x1'] * r['x2'] * r['x3'] * r[y_key] for r in results_table) / n

        print(f"  b0 = {b0:.3f}")
        print(f"  b1 = {b1:.3f} (X1)")
        print(f"  b2 = {b2:.3f} (X2)")
        print(f"  b3 = {b3:.3f} (X3)")
        print(f"  b12 = {b12:.3f}")
        print(f"  b13 = {b13:.3f}")
        print(f"  b23 = {b23:.3f}")
        print(f"  b123 = {b123:.3f}")

        print(f"\n  {y_key.upper()} = {b0:.3f} + {b1:.3f}*X1 + {b2:.3f}*X2 + {b3:.3f}*X3")

        effects = [('X1', abs(b1)), ('X2', abs(b2)), ('X3', abs(b3))]
        effects.sort(key=lambda x: x[1], reverse=True)
        print(f"\n  Ранг впливу:")
        for i, (name, eff) in enumerate(effects, 1):
            print(f"    {i}. {name}: {eff:.3f}")

    # висновки
    print("\n" + "=" * 60)
    print("ВИСНОВКИ")
    print("=" * 60)
    print("""
1. Y1 (завантаження резерву):
   - X3 (інтервал збоїв) найбільший вплив
   - Більша надійність -> менше резерву

2. Y2 (час передачі):
   - X2 (час передачі) прямий вплив
   - X1 впливає через чергу

3. Y3 (перервані):
   - X3 найбільший вплив
   - Надійніший канал -> менше переривань

Рекомендації:
- Для зменшення Y1: підвищити надійність
- Для зменшення Y2: швидша передача
- Для зменшення Y3: підвищити надійність
""")

    return results_table


def main():
    print("\n" + "=" * 60)
    print("ДОСЛІДЖЕННЯ МОДЕЛІ")
    print("Магістраль передачі даних - Варіант 13")
    print("=" * 60)

    run_factorial_experiment()

    print("\n" + "=" * 60)
    print("ГОТОВО")
    print("=" * 60)


if __name__ == "__main__":
    main()
