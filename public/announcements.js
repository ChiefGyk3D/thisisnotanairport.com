// Generated from data/announcements.json by scripts/generate_pa_audio.py.
// Static offline PA catalog: no live TTS server or remote requests.
(function (root) {
  'use strict';
  var data = {
  "schemaVersion": 1,
  "airline": "IDGAF Airlines",
  "airport": "ChiefGyk3D International",
  "playback": {
    "intervalSeconds": {
      "min": 45,
      "max": 90
    },
    "noRepeatUntilExhausted": true,
    "rarePoolChance": 0.05,
    "chimePauseMs": 250
  },
  "chime": {
    "id": "pa-chime",
    "durationMs": 1180,
    "postPauseMs": 250,
    "noteCount": 4,
    "available": true,
    "sources": [
      {
        "type": "audio/mp4",
        "src": "audio/chime.m4a"
      },
      {
        "type": "audio/mpeg",
        "src": "audio/chime.mp3"
      },
      {
        "type": "audio/wav",
        "src": "audio/chime.wav"
      }
    ]
  },
  "items": [
    {
      "id": "pa-01-welcome",
      "number": 1,
      "pool": "standard",
      "weight": 1,
      "topic": "welcome_announcement",
      "title": "Welcome Announcement",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Welcome to Chief Geeked International Airport, home of I Don't Give A Fuck Airlines. We understand that you have a choice when it comes to announcing your departure, and we sincerely wish you had exercised that choice elsewhere.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-01-welcome.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-01-welcome.mp3"
        }
      ]
    },
    {
      "id": "pa-02-final-boarding",
      "number": 2,
      "pool": "standard",
      "weight": 1,
      "topic": "stfu_69_fuck_off",
      "title": "Final Boarding Call",
      "flightCode": "STFU 69",
      "flightId": "stfu-69-fuck-off",
      "scheduleId": "stfu-69-fuck-off",
      "gate": "F69",
      "achievementId": null,
      "transcript": "This is the final boarding call for flight Sierra Tango Foxtrot Uniform sixty-nine, with nonstop service to Fuck Off. Passengers are reminded that boarding began approximately seventeen fucking paragraphs ago.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-02-final-boarding.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-02-final-boarding.mp3"
        }
      ]
    },
    {
      "id": "pa-03-emotional-baggage",
      "number": 3,
      "pool": "standard",
      "weight": 1,
      "topic": "excess_emotional_baggage",
      "title": "Emotional Baggage",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers traveling with emotional baggage are reminded that our maximum allowance is twenty-three kilograms. If your baggage exceeds the maximum takeoff weight of a Boeing seven forty-seven, please consult a licensed therapist before proceeding.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-03-emotional-baggage.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-03-emotional-baggage.mp3"
        }
      ]
    },
    {
      "id": "pa-04-lost-and-found",
      "number": 4,
      "pool": "standard",
      "weight": 1,
      "topic": "abandoned_opinion_b12",
      "title": "Lost and Found",
      "flightCode": "BYE 420",
      "flightId": "bye-420-nobody-asked",
      "scheduleId": "bye-420-nobody-asked",
      "gate": "B12",
      "achievementId": null,
      "transcript": "Would the passenger who left their unsolicited opinion at Gate B twelve please return to collect it? We have attempted to locate someone who gives a shit. Unfortunately, our search has been unsuccessful.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-04-lost-and-found.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-04-lost-and-found.mp3"
        }
      ]
    },
    {
      "id": "pa-05-security-screening",
      "number": 5,
      "pool": "standard",
      "weight": 1,
      "topic": "security_screening",
      "title": "Security Screening",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "The Transportation Shitposting Administration would like to remind passengers that concentrated bullshit is limited to one hundred milliliters per container. Several passengers have already exceeded their allowance simply by opening their mouths.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-05-security-screening.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-05-security-screening.mp3"
        }
      ]
    },
    {
      "id": "pa-06-unexpected-delays",
      "number": 6,
      "pool": "standard",
      "weight": 1,
      "topic": "unexpected_delays",
      "title": "Unexpected Delays",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "We regret to inform passengers that all flights to Common Sense have been indefinitely suspended due to insufficient demand.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-06-unexpected-delays.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-06-unexpected-delays.mp3"
        }
      ]
    },
    {
      "id": "pa-07-linux-passengers",
      "number": 7,
      "pool": "standard",
      "weight": 1,
      "topic": "linux_passengers",
      "title": "Linux Passengers",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Attention passengers traveling aboard Arch Linux Airways. We are aware that you use Arch, by the way. You have informed our check-in staff, security personnel, flight attendants, and several completely unrelated families in the food court.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-07-linux-passengers.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-07-linux-passengers.mp3"
        }
      ]
    },
    {
      "id": "pa-08-artificial-intelligence",
      "number": 8,
      "pool": "standard",
      "weight": 1,
      "topic": "artificial_intelligence",
      "title": "Artificial Intelligence",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": "A12",
      "achievementId": null,
      "transcript": "Would the passenger claiming that artificial intelligence has destroyed critical thinking please return to Gate A twelve? You appear to have commented on a twelve-minute video approximately six seconds after it began.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-08-artificial-intelligence.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-08-artificial-intelligence.mp3"
        }
      ]
    },
    {
      "id": "pa-09-frequent-fucker-rewards",
      "number": 9,
      "pool": "standard",
      "weight": 1,
      "topic": "frequent_fucker_rewards",
      "title": "Frequent Fucker Rewards",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Welcome back to our Frequent Fucker Rewards members. We understand that your previous departure was supposed to be permanent. Nevertheless, we have taken the liberty of saving your usual seat.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-09-frequent-fucker-rewards.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-09-frequent-fucker-rewards.mp3"
        }
      ]
    },
    {
      "id": "pa-10-connecting-flights",
      "number": 10,
      "pool": "standard",
      "weight": 1,
      "topic": "connecting_flights",
      "title": "Connecting Flights",
      "flightCode": "FAFO 666",
      "flightId": "fafo-666-find-out",
      "scheduleId": "fafo-666-find-out",
      "gate": "C04",
      "achievementId": null,
      "transcript": "Passengers connecting from Fuck Around to Find Out are advised that their connecting flight is now boarding. Please note that the consequences of your actions are included in the price of your original ticket.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-10-connecting-flights.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-10-connecting-flights.mp3"
        }
      ]
    },
    {
      "id": "pa-11-medical-assistance",
      "number": 11,
      "pool": "standard",
      "weight": 1,
      "topic": "medical_assistance",
      "title": "Medical Assistance",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": "C14",
      "achievementId": null,
      "transcript": "Would a qualified medical professional please report to Gate C fourteen? A passenger has encountered an opinion different from their own and appears to be experiencing a catastrophic failure of the central nervous system.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-11-medical-assistance.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-11-medical-assistance.mp3"
        }
      ]
    },
    {
      "id": "pa-12-airport-security",
      "number": 12,
      "pool": "standard",
      "weight": 1,
      "topic": "airport_security",
      "title": "Airport Security",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "For your safety and security, please do not leave your children, luggage, or unsubstantiated claims unattended. Unattended claims will be collected, fact-checked, and publicly embarrassed.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-12-airport-security.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-12-airport-security.mp3"
        }
      ]
    },
    {
      "id": "pa-13-customer-service",
      "number": 13,
      "pool": "standard",
      "weight": 1,
      "topic": "customer_service",
      "title": "Customer Service",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Your opinion is very important to us. Unfortunately, all of our customer service representatives are currently assisting passengers with significantly more interesting problems. Your estimated wait time is approximately eight hundred and forty-seven fucking years.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-13-customer-service.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-13-customer-service.mp3"
        }
      ]
    },
    {
      "id": "pa-14-flight-cancellation",
      "number": 14,
      "pool": "standard",
      "weight": 1,
      "topic": "shortage_of_fucks",
      "title": "Flight Cancellation",
      "flightCode": "BYE 420",
      "flightId": "bye-420-nobody-asked",
      "scheduleId": "bye-420-nobody-asked",
      "gate": "B12",
      "achievementId": null,
      "transcript": "We regret to announce that today's scheduled flight to Nobody Asked has been canceled. Upon further investigation, our operations team determined that nobody actually fucking asked.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-14-flight-cancellation.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-14-flight-cancellation.mp3"
        }
      ]
    },
    {
      "id": "pa-15-adhd-airlines",
      "number": 15,
      "pool": "standard",
      "weight": 1,
      "topic": "adhd_airlines",
      "title": "ADHD Airlines",
      "flightCode": "ADHD 001",
      "flightId": "adhd-001-the-kitchen",
      "scheduleId": "adhd-001-the-kitchen",
      "gate": "K01",
      "achievementId": null,
      "transcript": "Attention passengers traveling aboard flight A D H D one-oh-one to the kitchen. Your departure has been delayed while the captain attempts to remember what the fuck he went in there for.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-15-adhd-airlines.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-15-adhd-airlines.mp3"
        }
      ]
    },
    {
      "id": "pa-16-oy-vey-airways",
      "number": 16,
      "pool": "standard",
      "weight": 1,
      "topic": "oy_vey_airways",
      "title": "Oy Vey Airways",
      "flightCode": "OY  018",
      "flightId": "oy-018-promised-lan",
      "scheduleId": "oy-018-promised-lan",
      "gate": "613",
      "achievementId": null,
      "transcript": "Oy Vey Airways is pleased to announce boarding for flight six thirteen to the Promised LAN. Passengers are reminded that the estimated travel time is forty years, despite the destination being within reasonably convenient walking distance.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-16-oy-vey-airways.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-16-oy-vey-airways.mp3"
        }
      ]
    },
    {
      "id": "pa-17-priority-boarding",
      "number": 17,
      "pool": "standard",
      "weight": 1,
      "topic": "priority_boarding_opinions",
      "title": "Priority Boarding",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "We will now begin priority boarding for passengers traveling with small children, passengers requiring special assistance, and passengers who have been following this account for years and apparently believe that constitutes a fucking shareholder agreement.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-17-priority-boarding.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-17-priority-boarding.mp3"
        }
      ]
    },
    {
      "id": "pa-18-weather-advisory",
      "number": 18,
      "pool": "standard",
      "weight": 1,
      "topic": "weather_advisory",
      "title": "Weather Advisory",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Our meteorological department has issued a severe weather advisory for the comment section. We are currently experiencing heavy precipitation consisting entirely of grown adults crying over absolutely fucking nothing.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-18-weather-advisory.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-18-weather-advisory.mp3"
        }
      ]
    },
    {
      "id": "pa-19-cybersecurity-advisory",
      "number": 19,
      "pool": "standard",
      "weight": 1,
      "topic": "cybersecurity_advisory",
      "title": "Cybersecurity Advisory",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers are reminded never to share their boarding passes, passwords, or multifactor authentication codes with strangers. Especially the gentleman wearing a conference badge who just offered you a free USB drive in the parking lot.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-19-cybersecurity-advisory.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-19-cybersecurity-advisory.mp3"
        }
      ]
    },
    {
      "id": "pa-20-final-announcement",
      "number": 20,
      "pool": "standard",
      "weight": 1,
      "topic": "final_announcement",
      "title": "The Final Announcement",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "On behalf of the captain, the entire cabin crew, and absolutely nobody who requested an explanation, we would like to thank you for flying I Don't Give A Fuck Airlines. Please ensure that you have collected all personal belongings, emotional baggage, and remaining fragments of your dignity before leaving the aircraft. And once again, from the bottom of our hearts, have a pleasant fucking day.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-20-final-announcement.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-20-final-announcement.mp3"
        }
      ]
    },
    {
      "id": "pa-21-missing-father",
      "number": 21,
      "pool": "rare",
      "weight": 4,
      "topic": "missing_father",
      "title": "The Missing Father",
      "flightCode": "DAD 001",
      "flightId": "dad-001-the-milk-aisle",
      "scheduleId": "dad-001-the-milk-aisle",
      "gate": "M01",
      "achievementId": null,
      "transcript": "Would the father of the gentleman currently arguing in the comment section please report to the information desk? Your son has been waiting for you to return with the milk since nineteen ninety-eight.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-21-missing-father.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-21-missing-father.mp3"
        }
      ]
    },
    {
      "id": "pa-22-def-con-special",
      "number": 22,
      "pool": "rare",
      "weight": 4,
      "topic": "def_con_special",
      "title": "DEF CON Special",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Attention passengers returning from DEF CON. Our complimentary airport wireless network is currently broadcasting from approximately forty-seven different locations. Only one of them belongs to us. Good fucking luck.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-22-def-con-special.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-22-def-con-special.mp3"
        }
      ]
    },
    {
      "id": "pa-23-microsoft-advisory",
      "number": 23,
      "pool": "rare",
      "weight": 4,
      "topic": "microsoft_advisory",
      "title": "Microsoft Advisory",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers traveling aboard Microsoft Airlines are advised that their aircraft will restart in fifteen minutes to complete important updates. Unfortunately, selecting remind me later will have absolutely no effect.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-23-microsoft-advisory.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-23-microsoft-advisory.mp3"
        }
      ]
    },
    {
      "id": "pa-24-the-homelab",
      "number": 24,
      "pool": "rare",
      "weight": 4,
      "topic": "the_homelab",
      "title": "The Homelab",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the passenger attempting to bring a forty-two unit server rack aboard the aircraft as a personal item please report to security? We understand that you are saving money by self-hosting. Your credit card statement suggests otherwise.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-24-the-homelab.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-24-the-homelab.mp3"
        }
      ]
    },
    {
      "id": "pa-25-management",
      "number": 25,
      "pool": "rare",
      "weight": 1,
      "topic": "management",
      "title": "Management",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "The airport management team would like to address recent allegations that this entire facility was constructed in response to a single individual announcing their departure on social media. Those allegations are entirely accurate. We will be taking no further questions.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-25-management.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-25-management.mp3"
        }
      ]
    },
    {
      "id": "pa-26-linkedin-premium",
      "number": 26,
      "pool": "standard",
      "weight": 1,
      "topic": "linkedin_premium",
      "title": "LinkedIn Premium",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the gentleman currently standing on a chair in the departure lounge explaining how missing his flight taught him seven valuable lessons about business-to-business sales please sit the fuck down?",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-26-linkedin-premium.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-26-linkedin-premium.mp3"
        }
      ]
    },
    {
      "id": "pa-27-main-character-syndrome",
      "number": 27,
      "pool": "standard",
      "weight": 1,
      "topic": "main_character_syndrome",
      "title": "Main Character Syndrome",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers are reminded that while this may be the most important day of your life, for the rest of us, it is simply Tuesday.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-27-main-character-syndrome.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-27-main-character-syndrome.mp3"
        }
      ]
    },
    {
      "id": "pa-28-the-algorithm",
      "number": 28,
      "pool": "standard",
      "weight": 1,
      "topic": "the_algorithm",
      "title": "The Algorithm",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Attention passengers complaining that the algorithm keeps showing them content they dislike. Our records indicate that you have watched every video, read every comment, and returned on seventeen separate occasions to continue arguing. We believe we have identified the problem.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-28-the-algorithm.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-28-the-algorithm.mp3"
        }
      ]
    },
    {
      "id": "pa-29-complimentary-beverages",
      "number": 29,
      "pool": "standard",
      "weight": 1,
      "topic": "complimentary_beverages",
      "title": "Complimentary Beverages",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Our cabin crew will shortly begin serving complimentary beverages. Today's selections include coffee, tea, water, and a refreshing twenty-ounce bottle of shut the fuck up.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-29-complimentary-beverages.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-29-complimentary-beverages.mp3"
        }
      ]
    },
    {
      "id": "pa-30-flat-earth-airways",
      "number": 30,
      "pool": "standard",
      "weight": 1,
      "topic": "flat_earth_airways",
      "title": "Flat Earth Airways",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers traveling aboard Flat Earth Airways are advised that their flight has been canceled following a fundamental disagreement between the pilot and the navigation equipment.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-30-flat-earth-airways.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-30-flat-earth-airways.mp3"
        }
      ]
    },
    {
      "id": "pa-31-password-reset",
      "number": 31,
      "pool": "standard",
      "weight": 1,
      "topic": "password_reset",
      "title": "Password Reset",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the passenger who has forgotten their password please proceed to the customer service desk? Upon resetting your password, you will be informed that your new password cannot be the same as your previous password. We apologize for the inconvenience.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-31-password-reset.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-31-password-reset.mp3"
        }
      ]
    },
    {
      "id": "pa-32-the-influencer",
      "number": 32,
      "pool": "standard",
      "weight": 1,
      "topic": "the_influencer",
      "title": "The Influencer",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the passenger attempting to pay for their flight with exposure please proceed outside? There is an abundance of exposure available on the runway.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-32-the-influencer.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-32-the-influencer.mp3"
        }
      ]
    },
    {
      "id": "pa-33-spiritually-bankrupt-airlines",
      "number": 33,
      "pool": "standard",
      "weight": 1,
      "topic": "spiritually_bankrupt_airlines",
      "title": "Spiritually Bankrupt Airlines",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Spiritually Bankrupt Airlines would like to remind passengers that their ticket includes transportation to their destination. Seats, oxygen, emotional support, and the return of your luggage are available for an additional fee.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-33-spiritually-bankrupt-airlines.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-33-spiritually-bankrupt-airlines.mp3"
        }
      ]
    },
    {
      "id": "pa-34-unattended-children",
      "number": 34,
      "pool": "standard",
      "weight": 1,
      "topic": "unattended_children",
      "title": "Unattended Children",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the parents of the thirty-seven-year-old man currently having a temper tantrum in the departure lounge please collect their child? He has been informed repeatedly that other people are allowed to enjoy things.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-34-unattended-children.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-34-unattended-children.mp3"
        }
      ]
    },
    {
      "id": "pa-35-technical-difficulties",
      "number": 35,
      "pool": "standard",
      "weight": 1,
      "topic": "technical_difficulties",
      "title": "Technical Difficulties",
      "flightCode": "DNS 053",
      "flightId": "dns-053-localhost",
      "scheduleId": "dns-053-localhost",
      "gate": "127",
      "achievementId": null,
      "transcript": "We are currently experiencing technical difficulties with our departure board. Our engineering team has confirmed that the problem is, in fact, DNS. It is always fucking DNS.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-35-technical-difficulties.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-35-technical-difficulties.mp3"
        }
      ]
    },
    {
      "id": "pa-36-emergency-exits",
      "number": 36,
      "pool": "standard",
      "weight": 1,
      "topic": "emergency_exits",
      "title": "Emergency Exits",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Please take a moment to identify your nearest emergency exit. In the comments section, this may be conveniently located behind the three little dots you have apparently never noticed.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-36-emergency-exits.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-36-emergency-exits.mp3"
        }
      ]
    },
    {
      "id": "pa-37-cybersecurity-bootcamp",
      "number": 37,
      "pool": "standard",
      "weight": 1,
      "topic": "cybersecurity_bootcamp",
      "title": "The Cybersecurity Bootcamp",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers enrolled in our six-week commercial airline pilot bootcamp are advised that completion of the program does not guarantee employment as a senior fighter pilot with the United States Air Force.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-37-cybersecurity-bootcamp.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-37-cybersecurity-bootcamp.mp3"
        }
      ]
    },
    {
      "id": "pa-38-boarding-group-karen",
      "number": 38,
      "pool": "standard",
      "weight": 1,
      "topic": "boarding_group_karen",
      "title": "Boarding Group Karen",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": "K12",
      "achievementId": null,
      "transcript": "We are now inviting passengers who would like to speak with the manager to board through Gate K twelve. The manager has already departed on an earlier flight and has requested that we stop giving out his fucking location.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-38-boarding-group-karen.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-38-boarding-group-karen.mp3"
        }
      ]
    },
    {
      "id": "pa-39-the-podcast",
      "number": 39,
      "pool": "standard",
      "weight": 1,
      "topic": "the_podcast",
      "title": "The Podcast",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the three gentlemen who have assembled a folding table, four microphones, and absolutely no qualifications in the food court please discontinue their relationship advice podcast?",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-39-the-podcast.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-39-the-podcast.mp3"
        }
      ]
    },
    {
      "id": "pa-40-cloud-migration",
      "number": 40,
      "pool": "standard",
      "weight": 1,
      "topic": "cloud_migration",
      "title": "Cloud Migration",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Attention passengers. In an effort to reduce operating expenses, airport management has migrated all airport infrastructure to the cloud. We are now pleased to announce that operating expenses have increased by four hundred and seventy-three percent.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-40-cloud-migration.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-40-cloud-migration.mp3"
        }
      ]
    },
    {
      "id": "pa-41-emotional-support-animals",
      "number": 41,
      "pool": "standard",
      "weight": 1,
      "topic": "emotional_support_animals",
      "title": "Emotional Support Animals",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers are reminded that emotional support animals must remain under their owner's control at all times. A Discord moderator does not qualify as an emotional support animal.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-41-emotional-support-animals.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-41-emotional-support-animals.mp3"
        }
      ]
    },
    {
      "id": "pa-42-meaning-of-life",
      "number": 42,
      "pool": "standard",
      "weight": 1,
      "topic": "meaning_of_life",
      "title": "The Meaning of Life",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers aboard flight forty-two are reminded to remain calm, carry a towel, and refrain from attempting to calculate the meaning of life using Microsoft Excel.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-42-meaning-of-life.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-42-meaning-of-life.mp3"
        }
      ]
    },
    {
      "id": "pa-43-comment-section-expert",
      "number": 43,
      "pool": "standard",
      "weight": 1,
      "topic": "comment_section_expert",
      "title": "The Comment Section Expert",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the passenger who has extensive professional experience in medicine, international relations, electrical engineering, cybersecurity, constitutional law, and commercial aviation please report to the information desk? We have several employment opportunities available and would love to see your fucking resume.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-43-comment-section-expert.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-43-comment-section-expert.mp3"
        }
      ]
    },
    {
      "id": "pa-44-open-source",
      "number": 44,
      "pool": "standard",
      "weight": 1,
      "topic": "open_source",
      "title": "Open Source",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers traveling aboard Open Source Airlines are welcome to submit a pull request if they are dissatisfied with the aircraft. Passengers demanding immediate changes while contributing absolutely nothing are welcome to walk.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-44-open-source.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-44-open-source.mp3"
        }
      ]
    },
    {
      "id": "pa-45-wifi-password",
      "number": 45,
      "pool": "standard",
      "weight": 1,
      "topic": "wifi_password",
      "title": "The Wi-Fi Password",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "The complimentary airport wireless password is all lowercase, no spaces, followed by the number one. Once again, the password is literally the words all lowercase, no spaces, followed by the number one. Our technical support department has resigned.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-45-wifi-password.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-45-wifi-password.mp3"
        }
      ]
    },
    {
      "id": "pa-46-gym-bro",
      "number": 46,
      "pool": "standard",
      "weight": 1,
      "topic": "gym_bro",
      "title": "The Gym Bro",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Would the gentleman currently consuming his fourth container of chicken and rice in the departure lounge please report to customs? We have several questions regarding the contents of your allegedly natural pre-workout supplement.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-46-gym-bro.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-46-gym-bro.mp3"
        }
      ]
    },
    {
      "id": "pa-47-cryptocurrency-exchange",
      "number": 47,
      "pool": "standard",
      "weight": 1,
      "topic": "cryptocurrency_exchange",
      "title": "The Cryptocurrency Exchange",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": null,
      "transcript": "Passengers traveling aboard Cryptocurrency Airways are advised that their flight has been decentralized. Neither the aircraft, the airline, nor the location of your money can currently be determined.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-47-cryptocurrency-exchange.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-47-cryptocurrency-exchange.mp3"
        }
      ]
    },
    {
      "id": "pa-48-corporate-restructuring",
      "number": 48,
      "pool": "standard",
      "weight": 1,
      "topic": "corporate_restructuring",
      "title": "The Corporate Restructuring",
      "flightCode": "CEO 001",
      "flightId": "ceo-001-record-profits",
      "scheduleId": "ceo-001-record-profits",
      "gate": "A01",
      "achievementId": null,
      "transcript": "Following a successful year of record-breaking profits, airport management has made the difficult decision to eliminate both pilots from your upcoming flight. We appreciate your flexibility during this exciting transition.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-48-corporate-restructuring.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-48-corporate-restructuring.mp3"
        }
      ]
    },
    {
      "id": "pa-49-yubikey",
      "number": 49,
      "pool": "standard",
      "weight": 1,
      "topic": "yubikey",
      "title": "The YubiKey",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": "F02",
      "achievementId": null,
      "transcript": "Would the passenger who has lost their only hardware security key please report to Gate F two? We distinctly remember telling you to purchase a fucking backup.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-49-yubikey.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-49-yubikey.mp3"
        }
      ]
    },
    {
      "id": "pa-50-formal-apology",
      "number": 50,
      "pool": "rare",
      "weight": 1,
      "topic": "formal_apology",
      "title": "The Formal Apology",
      "flightCode": null,
      "flightId": null,
      "scheduleId": null,
      "gate": null,
      "achievementId": "fiscal_irresponsibility",
      "transcript": "Airport management would like to issue a formal apology to anyone who believes the construction of an entire international airport, complete with a functioning departure board, baggage handling system, and public announcement infrastructure, was an excessive response to someone announcing that they were unfollowing us. After careful consideration, we have determined that we could have handled the situation differently. We are therefore pleased to announce the construction of a second terminal.",
      "audioReady": true,
      "sources": [
        {
          "type": "audio/mp4",
          "src": "audio/pa-50-formal-apology.m4a"
        },
        {
          "type": "audio/mpeg",
          "src": "audio/pa-50-formal-apology.mp3"
        }
      ]
    }
  ]
};

  function normalizeKey(value) {
    if (typeof value !== 'string') {
      return '';
    }
    return value.trim().toLowerCase().replace(/\s+/g, '');
  }

  function byId(id) {
    for (var i = 0; i < data.items.length; i += 1) {
      if (data.items[i].id === id) {
        return data.items[i];
      }
    }
    return null;
  }

  function byPool(pool) {
    return data.items.filter(function (item) {
      return item.pool === pool;
    });
  }

  function allForFlight(key) {
    var needle = normalizeKey(key);
    if (!needle) {
      return [];
    }
    return data.items.filter(function (item) {
      return (
        normalizeKey(item.scheduleId) === needle ||
        normalizeKey(item.flightCode) === needle
      );
    });
  }

  function forFlight(key) {
    var matches = allForFlight(key);
    return matches.length > 0 ? matches[0] : null;
  }

  function listReady() {
    return data.items.filter(function (item) {
      return item.audioReady === true;
    });
  }

  function pickWeighted(items, rng) {
    var total = 0;
    for (var i = 0; i < items.length; i += 1) {
      total += items[i].weight || 1;
    }
    var cursor = rng() * total;
    for (var j = 0; j < items.length; j += 1) {
      cursor -= items[j].weight || 1;
      if (cursor < 0) {
        return items[j];
      }
    }
    return items[items.length - 1];
  }

  function createScheduler(rngFn) {
    var rng = typeof rngFn === 'function' ? rngFn : Math.random;
    var standard = byPool('standard');
    var rare = byPool('rare');
    var remainingStandard = [];

    function refillStandard() {
      remainingStandard = standard.slice();
      for (var i = remainingStandard.length - 1; i > 0; i -= 1) {
        var swap = Math.floor(rng() * (i + 1));
        var tmp = remainingStandard[i];
        remainingStandard[i] = remainingStandard[swap];
        remainingStandard[swap] = tmp;
      }
    }

    function nextDelayMs() {
      var minS = data.playback.intervalSeconds.min;
      var maxS = data.playback.intervalSeconds.max;
      return Math.round((minS + rng() * (maxS - minS)) * 1000);
    }

    function next() {
      if (rare.length > 0 && rng() < data.playback.rarePoolChance) {
        return pickWeighted(rare, rng);
      }
      if (remainingStandard.length === 0) {
        refillStandard();
      }
      return remainingStandard.pop() || null;
    }

    function reset() {
      remainingStandard = [];
    }

    return Object.freeze({
      next: next,
      nextDelayMs: nextDelayMs,
      reset: reset
    });
  }

  var api = {
    schemaVersion: data.schemaVersion,
    airline: data.airline,
    airport: data.airport,
    playback: data.playback,
    chime: data.chime,
    items: data.items,
    byId: byId,
    byPool: byPool,
    allForFlight: allForFlight,
    forFlight: forFlight,
    listReady: listReady,
    createScheduler: createScheduler
  };

  root.IDGAFAnnouncements = Object.freeze(api);
})(typeof window !== 'undefined' ? window : globalThis);
