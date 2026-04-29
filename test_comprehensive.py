from tests.test_comprehensive import CalderTestSuite


if __name__ == "__main__":
    suite = CalderTestSuite()
    try:
        ok = suite.run_all_tests()
        suite.generate_report()
        suite.take_screenshots()
        raise SystemExit(0 if ok else 1)
    finally:
        suite.stop_server()
