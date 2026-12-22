const results = {
  "adaptive": {
    "total": 36000,
    "passed": 17,
    "tasks": [
      {
        "prompt": "Return the currency code for India",
        "expected": "INR",
        "score": 6,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Uppercase the word invoice",
        "expected": "INVOICE",
        "score": 4,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "What is 14 plus 8?",
        "expected": "22",
        "score": 5,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Return the domain of help@example.org",
        "expected": "example.org",
        "score": 5,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Extract the order number from Order 918",
        "expected": "918",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Classify refund request as billing or shipping",
        "expected": "billing",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Convert 2 kg to grams as digits",
        "expected": "2000",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Return the last digit of 371",
        "expected": "1",
        "score": 6,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Count distinct letters in banana",
        "expected": "3",
        "score": 5,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Return 15 percent of 80",
        "expected": "12",
        "score": 5,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Return the first month in English",
        "expected": "January",
        "score": 6,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:unavailable",
          "premium:pass"
        ]
      },
      {
        "prompt": "Count the letter r in strawberry",
        "expected": "3",
        "score": 6,
        "cost": 3500,
        "passed": false,
        "trace": [
          "economy:reject",
          "premium:reject"
        ]
      },
      {
        "prompt": "Compare 9.11 and 9.9 then return the larger decimal",
        "expected": "9.9",
        "score": 29,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Double 17 then subtract 8 then halve the result",
        "expected": "13",
        "score": 29,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Return HOLD unless stock exceeds 10 then return GO for stock 10",
        "expected": "HOLD",
        "score": 32,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Compare 2 hours with 90 minutes then give the difference in minutes",
        "expected": "30",
        "score": 32,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Infer the next square after 1 4 9 then add 2",
        "expected": "18",
        "score": 31,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Compare 5 dozen and 58 units then give the larger count",
        "expected": "60",
        "score": 31,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      }
    ],
    "per_pass": 2117.65
  },
  "economy": {
    "total": 9000,
    "passed": 10,
    "tasks": [
      {
        "prompt": "Return the currency code for India",
        "expected": "INR",
        "score": 6,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Uppercase the word invoice",
        "expected": "INVOICE",
        "score": 4,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "What is 14 plus 8?",
        "expected": "22",
        "score": 5,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Return the domain of help@example.org",
        "expected": "example.org",
        "score": 5,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Extract the order number from Order 918",
        "expected": "918",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Classify refund request as billing or shipping",
        "expected": "billing",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Convert 2 kg to grams as digits",
        "expected": "2000",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Return the last digit of 371",
        "expected": "1",
        "score": 6,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Count distinct letters in banana",
        "expected": "3",
        "score": 5,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:reject"
        ]
      },
      {
        "prompt": "Return 15 percent of 80",
        "expected": "12",
        "score": 5,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:reject"
        ]
      },
      {
        "prompt": "Return the first month in English",
        "expected": "January",
        "score": 6,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:unavailable"
        ]
      },
      {
        "prompt": "Count the letter r in strawberry",
        "expected": "3",
        "score": 6,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:reject"
        ]
      },
      {
        "prompt": "Compare 9.11 and 9.9 then return the larger decimal",
        "expected": "9.9",
        "score": 29,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:reject"
        ]
      },
      {
        "prompt": "Double 17 then subtract 8 then halve the result",
        "expected": "13",
        "score": 29,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:reject"
        ]
      },
      {
        "prompt": "Return HOLD unless stock exceeds 10 then return GO for stock 10",
        "expected": "HOLD",
        "score": 32,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:reject"
        ]
      },
      {
        "prompt": "Compare 2 hours with 90 minutes then give the difference in minutes",
        "expected": "30",
        "score": 32,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Infer the next square after 1 4 9 then add 2",
        "expected": "18",
        "score": 31,
        "cost": 500,
        "passed": false,
        "trace": [
          "economy:reject"
        ]
      },
      {
        "prompt": "Compare 5 dozen and 58 units then give the larger count",
        "expected": "60",
        "score": 31,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      }
    ],
    "per_pass": 900.0
  },
  "premium": {
    "total": 54000,
    "passed": 17,
    "tasks": [
      {
        "prompt": "Return the currency code for India",
        "expected": "INR",
        "score": 6,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Uppercase the word invoice",
        "expected": "INVOICE",
        "score": 4,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "What is 14 plus 8?",
        "expected": "22",
        "score": 5,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Return the domain of help@example.org",
        "expected": "example.org",
        "score": 5,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Extract the order number from Order 918",
        "expected": "918",
        "score": 7,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Classify refund request as billing or shipping",
        "expected": "billing",
        "score": 7,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Convert 2 kg to grams as digits",
        "expected": "2000",
        "score": 7,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Return the last digit of 371",
        "expected": "1",
        "score": 6,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Count distinct letters in banana",
        "expected": "3",
        "score": 5,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Return 15 percent of 80",
        "expected": "12",
        "score": 5,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Return the first month in English",
        "expected": "January",
        "score": 6,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Count the letter r in strawberry",
        "expected": "3",
        "score": 6,
        "cost": 3000,
        "passed": false,
        "trace": [
          "premium:reject"
        ]
      },
      {
        "prompt": "Compare 9.11 and 9.9 then return the larger decimal",
        "expected": "9.9",
        "score": 29,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Double 17 then subtract 8 then halve the result",
        "expected": "13",
        "score": 29,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Return HOLD unless stock exceeds 10 then return GO for stock 10",
        "expected": "HOLD",
        "score": 32,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Compare 2 hours with 90 minutes then give the difference in minutes",
        "expected": "30",
        "score": 32,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Infer the next square after 1 4 9 then add 2",
        "expected": "18",
        "score": 31,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      },
      {
        "prompt": "Compare 5 dozen and 58 units then give the larger count",
        "expected": "60",
        "score": 31,
        "cost": 3000,
        "passed": true,
        "trace": [
          "premium:pass"
        ]
      }
    ],
    "per_pass": 3176.47
  },
  "cascade": {
    "total": 33000,
    "passed": 17,
    "tasks": [
      {
        "prompt": "Return the currency code for India",
        "expected": "INR",
        "score": 6,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Uppercase the word invoice",
        "expected": "INVOICE",
        "score": 4,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "What is 14 plus 8?",
        "expected": "22",
        "score": 5,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Return the domain of help@example.org",
        "expected": "example.org",
        "score": 5,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Extract the order number from Order 918",
        "expected": "918",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Classify refund request as billing or shipping",
        "expected": "billing",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Convert 2 kg to grams as digits",
        "expected": "2000",
        "score": 7,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Return the last digit of 371",
        "expected": "1",
        "score": 6,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Count distinct letters in banana",
        "expected": "3",
        "score": 5,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Return 15 percent of 80",
        "expected": "12",
        "score": 5,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Return the first month in English",
        "expected": "January",
        "score": 6,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:unavailable",
          "premium:pass"
        ]
      },
      {
        "prompt": "Count the letter r in strawberry",
        "expected": "3",
        "score": 6,
        "cost": 3500,
        "passed": false,
        "trace": [
          "economy:reject",
          "premium:reject"
        ]
      },
      {
        "prompt": "Compare 9.11 and 9.9 then return the larger decimal",
        "expected": "9.9",
        "score": 29,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Double 17 then subtract 8 then halve the result",
        "expected": "13",
        "score": 29,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Return HOLD unless stock exceeds 10 then return GO for stock 10",
        "expected": "HOLD",
        "score": 32,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Compare 2 hours with 90 minutes then give the difference in minutes",
        "expected": "30",
        "score": 32,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      },
      {
        "prompt": "Infer the next square after 1 4 9 then add 2",
        "expected": "18",
        "score": 31,
        "cost": 3500,
        "passed": true,
        "trace": [
          "economy:reject",
          "premium:pass"
        ]
      },
      {
        "prompt": "Compare 5 dozen and 58 units then give the larger count",
        "expected": "60",
        "score": 31,
        "cost": 500,
        "passed": true,
        "trace": [
          "economy:pass"
        ]
      }
    ],
    "per_pass": 1941.18
  }
};
