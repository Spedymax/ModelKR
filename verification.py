# Верифікація імітаційної моделі
# Курсовий проект - Варіант 13

import random
import math
from main import (
    DataTransmissionSimulation,
    ARRIVAL_MIN, ARRIVAL_MAX,
    TRANSMISSION_MIN, TRANSMISSION_MAX,
    FAILURE_MIN, FAILURE_MAX,
    RECOVERY_MIN, RECOVERY_MAX,
    SWITCH_TIME
)


def test_no_failures():
    """Тест без збоїв - порівняння з G/G/1"""
    print("\n" + "=" * 60)
    print("ТЕСТ 1: Система без збоїв")
    print("=" * 60)

    class SimulationNoFailures(DataTransmissionSimulation):
        def run(self, verbose=False):
            self.reset()
            from main import gen_arrival_interval, EVENT_ARRIVAL
            self.calendar.schedule(gen_arrival_interval(), EVENT_ARRIVAL)

            while not self.calendar.is_empty():
                event = self.calendar.get_next()
                event_time, event_type, event_data = event

                if event_time > self.simulation_time:
                    break

                self.current_time = event_time

                if event_type == 1:
                    self._handle_arrival(verbose)
                elif event_type == 2:
                    self._handle_end_transmission(event_data, verbose)

            return self.get_results()

    sim = SimulationNoFailures(simulation_time=10000, seed=42)
    results = sim.run()

    # теоретичні значення
    lambda_arr = 1 / ((ARRIVAL_MIN + ARRIVAL_MAX) / 2)
    mu_serv = 1 / ((TRANSMISSION_MIN + TRANSMISSION_MAX) / 2)
    rho = lambda_arr / mu_serv
    expected_time = (TRANSMISSION_MIN + TRANSMISSION_MAX) / 2

    print(f"\nТеорія:")
    print(f"  lambda = {lambda_arr:.4f}")
    print(f"  mu = {mu_serv:.4f}")
    print(f"  rho = {rho:.4f}")
    print(f"  E[s] = {expected_time:.2f} с")

    print(f"\nМоделювання:")
    print(f"  Всього: {results['total_messages']}")
    print(f"  Передано: {results['transmitted_messages']}")
    print(f"  Перервано: {results['interrupted_messages']}")
    print(f"  Збоїв: {results['failures_count']}")
    print(f"  Сер. час: {results['avg_transmission_time']:.2f} с")

    error = abs(results['avg_transmission_time'] - expected_time) / expected_time * 100
    print(f"\nВідхилення: {error:.2f}%")

    assert results['failures_count'] == 0
    assert results['interrupted_messages'] == 0
    assert error < 12

    print("\n[OK] ТЕСТ 1 ПРОЙДЕНО")
    return True


def test_failure_frequency():
    """Тест частоти збоїв"""
    print("\n" + "=" * 60)
    print("ТЕСТ 2: Частота збоїв")
    print("=" * 60)

    mean_failure = (FAILURE_MIN + FAILURE_MAX) / 2
    mean_recovery = (RECOVERY_MIN + RECOVERY_MAX) / 2
    cycle_time = mean_failure + mean_recovery
    theory_rate = 1 / cycle_time * 3600

    print(f"\nТеорія:")
    print(f"  Сер. інтервал збоїв: {mean_failure:.0f} с")
    print(f"  Сер. час відновлення: {mean_recovery:.0f} с")
    print(f"  Час циклу: {cycle_time:.0f} с")
    print(f"  Частота: {theory_rate:.2f} зб/год")

    rates = []
    for seed in range(1, 11):
        sim = DataTransmissionSimulation(simulation_time=20000, seed=seed)
        res = sim.run()
        rates.append(res['failure_rate'] * 3600)

    avg_rate = sum(rates) / len(rates)
    print(f"\nМоделювання (10 запусків):")
    print(f"  Середня частота: {avg_rate:.2f} зб/год")
    print(f"  Мін: {min(rates):.2f}, Макс: {max(rates):.2f}")

    error = abs(avg_rate - theory_rate) / theory_rate * 100
    print(f"\nВідхилення: {error:.2f}%")

    assert error < 15

    print("\n[OK] ТЕСТ 2 ПРОЙДЕНО")
    return True


def test_backup_utilization():
    """Тест завантаження резерву"""
    print("\n" + "=" * 60)
    print("ТЕСТ 3: Завантаження резервного каналу")
    print("=" * 60)

    mean_failure = (FAILURE_MIN + FAILURE_MAX) / 2
    mean_recovery = (RECOVERY_MIN + RECOVERY_MAX) / 2
    theory_downtime = mean_recovery / (mean_failure + mean_recovery)

    print(f"\nТеорія:")
    print(f"  Частка простою: {theory_downtime * 100:.2f}%")

    utils = []
    for seed in range(1, 11):
        sim = DataTransmissionSimulation(simulation_time=20000, seed=seed)
        res = sim.run()
        utils.append(res['backup_utilization'] * 100)

    avg_util = sum(utils) / len(utils)
    print(f"\nМоделювання (10 запусків):")
    print(f"  Сер. завантаження: {avg_util:.2f}%")
    print(f"  Мін: {min(utils):.2f}%, Макс: {max(utils):.2f}%")

    print(f"\nПеревірка: {avg_util:.2f}% < {theory_downtime * 100:.2f}%")

    assert avg_util <= theory_downtime * 100 * 1.2
    assert avg_util > 0

    print("\n[OK] ТЕСТ 3 ПРОЙДЕНО")
    return True


def test_interrupted_messages():
    """Тест перерваних повідомлень"""
    print("\n" + "=" * 60)
    print("ТЕСТ 4: Перервані повідомлення")
    print("=" * 60)

    mean_service = (TRANSMISSION_MIN + TRANSMISSION_MAX) / 2
    mean_failure = (FAILURE_MIN + FAILURE_MAX) / 2
    mean_arrival = (ARRIVAL_MIN + ARRIVAL_MAX) / 2
    rho = mean_service / mean_arrival

    print(f"\nТеорія:")
    print(f"  Повід. між збоями: ~{mean_failure / mean_arrival:.1f}")
    print(f"  rho = {rho:.3f}")

    interrupted_list = []
    failures_list = []
    for seed in range(1, 11):
        sim = DataTransmissionSimulation(simulation_time=20000, seed=seed)
        res = sim.run()
        interrupted_list.append(res['interrupted_messages'])
        failures_list.append(res['failures_count'])

    avg_int = sum(interrupted_list) / len(interrupted_list)
    avg_fail = sum(failures_list) / len(failures_list)
    ratio = avg_int / avg_fail if avg_fail > 0 else 0

    print(f"\nМоделювання (10 запусків):")
    print(f"  Сер. збоїв: {avg_fail:.1f}")
    print(f"  Сер. перерваних: {avg_int:.1f}")
    print(f"  Відношення: {ratio:.3f}")

    assert avg_int <= avg_fail
    assert avg_int > 0

    print("\n[OK] ТЕСТ 4 ПРОЙДЕНО")
    return True


def test_transmission_time_distribution():
    """Тест розподілу часу"""
    print("\n" + "=" * 60)
    print("ТЕСТ 5: Розподіл часу передачі")
    print("=" * 60)

    min_time = TRANSMISSION_MIN
    max_possible = TRANSMISSION_MAX + SWITCH_TIME + TRANSMISSION_MAX

    sim = DataTransmissionSimulation(simulation_time=50000, seed=42)
    results = sim.run()

    print(f"\nТеорія:")
    print(f"  Мін. час: {min_time:.0f} с")
    print(f"  При перериванні: до ~{max_possible:.0f} с")

    print(f"\nМоделювання:")
    print(f"  Мін: {results['min_transmission_time']:.2f} с")
    print(f"  Макс: {results['max_transmission_time']:.2f} с")
    print(f"  Середній: {results['avg_transmission_time']:.2f} с")
    print(f"  Стд: {results['std_transmission_time']:.2f} с")

    assert results['min_transmission_time'] >= min_time - 0.1
    assert results['max_transmission_time'] > results['avg_transmission_time']

    print("\n[OK] ТЕСТ 5 ПРОЙДЕНО")
    return True


def test_deterministic():
    """Детермінований тест"""
    print("\n" + "=" * 60)
    print("ТЕСТ 6: Детермінований тест")
    print("=" * 60)

    print("\nЗапуск з verbose=True:")
    print("-" * 50)

    sim = DataTransmissionSimulation(simulation_time=100, seed=123)
    results = sim.run(verbose=True)

    print("-" * 50)
    print(f"\nРезультати (T=100 с):")
    print(f"  Надійшло: {results['total_messages']}")
    print(f"  Передано: {results['transmitted_messages']}")
    print(f"  Збоїв: {results['failures_count']}")

    expected = 100 / ((ARRIVAL_MIN + ARRIVAL_MAX) / 2)
    print(f"\nОчікувано ~{expected:.0f} повідомлень")

    assert results['total_messages'] > 5
    assert results['total_messages'] < 20

    print("\n[OK] ТЕСТ 6 ПРОЙДЕНО")
    return True


def test_stability():
    """Тест стабільності"""
    print("\n" + "=" * 60)
    print("ТЕСТ 7: Стабільність")
    print("=" * 60)

    results_all = []
    for seed in range(1, 21):
        sim = DataTransmissionSimulation(simulation_time=10000, seed=seed)
        results_all.append(sim.run())

    backup_list = [r['backup_utilization'] * 100 for r in results_all]
    time_list = [r['avg_transmission_time'] for r in results_all]
    fail_list = [r['failures_count'] for r in results_all]

    def cv(vals):
        mean = sum(vals) / len(vals)
        std = math.sqrt(sum((x - mean) ** 2 for x in vals) / len(vals))
        return std / mean * 100 if mean > 0 else 0

    print(f"\n20 запусків:")
    print(f"\nЗавантаження резерву:")
    print(f"  Середнє: {sum(backup_list)/len(backup_list):.2f}%")
    print(f"  CV: {cv(backup_list):.2f}%")

    print(f"\nЧас передачі:")
    print(f"  Середнє: {sum(time_list)/len(time_list):.2f} с")
    print(f"  CV: {cv(time_list):.2f}%")

    print(f"\nЗбої:")
    print(f"  Середнє: {sum(fail_list)/len(fail_list):.1f}")
    print(f"  CV: {cv(fail_list):.2f}%")

    assert cv(backup_list) < 20
    assert cv(time_list) < 20

    print("\n[OK] ТЕСТ 7 ПРОЙДЕНО")
    return True


def main():
    print("\n" + "=" * 60)
    print("ВЕРИФІКАЦІЯ МОДЕЛІ")
    print("=" * 60)

    tests = [
        ("Без збоїв", test_no_failures),
        ("Частота збоїв", test_failure_frequency),
        ("Завантаження резерву", test_backup_utilization),
        ("Перервані повідомлення", test_interrupted_messages),
        ("Розподіл часу", test_transmission_time_distribution),
        ("Детермінований", test_deterministic),
        ("Стабільність", test_stability),
    ]

    passed = 0
    failed = 0

    for name, test_func in tests:
        try:
            test_func()
            passed += 1
        except AssertionError as e:
            print(f"\n[FAIL] {name}: {e}")
            failed += 1
        except Exception as e:
            print(f"\n[ERROR] {name}: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print("ПІДСУМОК")
    print("=" * 60)
    print(f"Пройдено: {passed}/{len(tests)}")
    print(f"Не пройдено: {failed}/{len(tests)}")

    if failed == 0:
        print("\n[OK] ВЕРИФІКАЦІЯ УСПІШНА")
    else:
        print("\n[FAIL] ВЕРИФІКАЦІЯ НЕ ПРОЙДЕНА")

    return failed == 0


if __name__ == "__main__":
    main()
