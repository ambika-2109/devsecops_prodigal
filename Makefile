.PHONY: test

test:
	python3 -m unittest discover -s app -p 'test_*.py'
