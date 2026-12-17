"""Time-travel accident scenarios, grouped by course topic.

These are FICTIONAL training cases. Each one only needs ideas taught in that topic's lesson
(app/agent/db/data/<lesson>.txt). Students only see a scenario after pressing Start.
"spoilers" are regex patterns (matched at the start of a word) that hints must not contain.
"secret" is used for grading and is sent only once the session is over.
To add a scenario, append a dict with a unique "id" and one of the TOPICS keys.
"""

TOPICS: dict[str, dict] = {
    "aerodynamics-basics": {"title": "Aerodynamics Basics", "lesson": "aerodynamics_basics.txt"},
    "forces-and-motion": {"title": "Forces and Motion", "lesson": "forces_and_motion.txt"},
    "airplane-components": {"title": "Airplane Components", "lesson": "airplane_components.txt"},
}

SCENARIOS: list[dict] = [
    {
        "id": 'slow-climb-1940',
        "topic": 'aerodynamics-basics',
        "year": 1940,
        "title": 'One Pull Too Far',
        "story": 'A small plane is coming in slowly to land. The pilot sees he is too low and pulls the nose up sharply. The plane shakes, one wing drops and it falls.',
        "weather": 'Calm, clear morning.',
        "clues": [
            'The pilot did not add engine power.',
            'The plane shook just before it fell.',
            'The nose was very high compared with the direction the plane was actually moving.',
        ],
        "spoilers": [r"stall", r"angle[ -]of[ -]attack", r"aoa\b", r"critical angle", r"separat"],
        "secret": {
            "root_cause": 'Stall: the wing exceeded its critical angle of attack when the pilot pulled up sharply at low speed.',
            "solutions": [
                'Lower the nose to reduce angle of attack',
                'Add power to gain airspeed',
                'Keep a safe approach speed and go around early if too low',
            ],
        },
    },
    {
        "id": 'frosty-wings-1942',
        "topic": 'aerodynamics-basics',
        "year": 1942,
        "title": 'The White Morning',
        "story": 'A mail plane starts its take-off run at dawn, lifts off with difficulty, cannot climb and comes down in a field.',
        "weather": 'Cold, clear night followed by a freezing morning.',
        "clues": [
            'The plane stood outside all night.',
            'The upper wing surfaces felt rough and white.',
            'The load and engine were the same as on a normal day.',
        ],
        "spoilers": [r"frost", r"ice\b", r"icing", r"contaminat", r"barf"],
        "secret": {
            "root_cause": 'Frost on the wings disturbed the airflow, causing early flow separation, less lift and more drag.',
            "solutions": [
                'Remove all frost so the wing surface is clean and smooth before take-off',
                'Inspect the wing surfaces before every flight',
                'Protect the wings with covers overnight',
            ],
        },
    },
    {
        "id": 'hot-mountain-1948',
        "topic": 'aerodynamics-basics',
        "year": 1948,
        "title": 'The Short Mountain Runway',
        "story": 'A fully loaded plane takes off from a high mountain airfield at noon and cannot clear the trees at the end of the runway.',
        "weather": 'Very hot, with no wind.',
        "clues": [
            'The airfield is high in the mountains.',
            'The same load flies safely from a sea-level airfield.',
            'The pilot used the same take-off speed and distance as usual.',
        ],
        "spoilers": [r"density", r"dense", r"thin(ner)? air", r"altitude"],
        "secret": {
            "root_cause": 'Low air density (high altitude and heat) reduced lift and performance for a heavy plane on a short runway.',
            "solutions": [
                'Reduce the load for hot and high conditions',
                'Use more runway and reach a higher speed before lifting off',
                'Calculate take-off performance for air density before departure',
            ],
        },
    },
    {
        "id": 'too-many-crates-1946',
        "topic": 'forces-and-motion',
        "year": 1946,
        "title": 'Just One More Crate',
        "story": 'A cargo plane uses almost the whole runway, barely leaves the ground and sinks back into the ground beyond it.',
        "weather": 'Mild weather, light wind.',
        "clues": [
            'Extra crates were added at the last minute.',
            'Nobody weighed the new cargo.',
            'The engines were running normally.',
        ],
        "spoilers": [r"overload", r"weigh", r"too heavy", r"wazan"],
        "secret": {
            "root_cause": 'The plane was overloaded: weight was too high for the available lift, and the extra mass reduced acceleration.',
            "solutions": [
                'Weigh all cargo and respect the maximum take-off weight',
                'Remove the extra load',
                'Calculate take-off distance for the actual weight',
            ],
        },
    },
    {
        "id": 'tail-heavy-1947',
        "topic": 'forces-and-motion',
        "year": 1947,
        "title": 'The Nose That Would Not Stay Down',
        "story": "Just after take-off, a plane's nose keeps rising by itself. The pilot pushes forward but cannot control it, and the plane stalls.",
        "weather": 'Calm and clear.',
        "clues": [
            'All the heavy bags were placed at the back of the cabin.',
            'Total weight was within the limit.',
            'The elevator was moving correctly.',
        ],
        "spoilers": [r"cent(er|re) of gravity", r"cg\b", r"aft\b", r"tail[ -]heavy", r"balance"],
        "secret": {
            "root_cause": 'The centre of gravity was behind the approved limit, making the plane unstable in pitch and hard to control.',
            "solutions": [
                'Move heavy items forward so the centre of gravity is within limits',
                'Do a weight and balance calculation before flight',
                'Secure cargo so it cannot shift',
            ],
        },
    },
    {
        "id": 'long-landing-1949',
        "topic": 'forces-and-motion',
        "year": 1949,
        "title": 'Running Out of Runway',
        "story": 'A plane touches down far along the runway at high speed and rolls off the end into a ditch.',
        "weather": 'Dry day with a light wind from behind the plane.',
        "clues": [
            'The approach was much faster than normal.',
            'The flaps were not used.',
            'The pilot touched down halfway along the runway.',
        ],
        "spoilers": [r"tailwind", r"too fast", r"flap", r"excess(ive)? speed"],
        "secret": {
            "root_cause": 'Too much speed and too little stopping distance: with low drag and a tailwind the forces could not slow the plane in time.',
            "solutions": [
                'Go around when fast or long',
                'Fly the correct approach speed and use flaps to add drag',
                'Land into the wind and touch down near the start, then brake',
            ],
        },
    },
    {
        "id": 'locked-elevator-1941',
        "topic": 'airplane-components',
        "year": 1941,
        "title": 'The Stuck Tail',
        "story": 'A plane speeds down the runway but the pilot cannot raise the nose. It runs off the end.',
        "weather": 'Windy the night before, calm at take-off.',
        "clues": [
            'Wooden blocks had been fitted to the tail surfaces to stop the wind moving them.',
            'The control column would not move back and forth.',
            'The crew was in a hurry and skipped their checks.',
        ],
        "spoilers": [r"gust lock", r"control lock", r"lock", r"elevator"],
        "secret": {
            "root_cause": 'The elevator was still locked by gust locks, so there was no pitch control.',
            "solutions": [
                'Remove all control locks before flight',
                'Check full and free movement of the controls before take-off',
                'Abort the take-off early when the controls do not respond',
                'Make control locks highly visible with warning flags',
            ],
        },
    },
    {
        "id": 'blind-airspeed-1950',
        "topic": 'airplane-components',
        "year": 1950,
        "title": 'The Lying Needle',
        "story": 'A plane takes off and climbs. The pilot reads a wrong airspeed, keeps pulling the nose up, and the plane stalls.',
        "weather": 'Warm, calm and hazy.',
        "clues": [
            'The plane had been parked outside for three days.',
            'During the take-off run the airspeed needle barely moved.',
            'A mechanic found an insect nest inside a small forward-facing tube.',
        ],
        "spoilers": [r"pitot", r"block"],
        "secret": {
            "root_cause": 'A blocked pitot tube made the airspeed indicator unreliable.',
            "solutions": [
                'Cover the pitot tube when parked and inspect it before flight',
                'Abort the take-off when the airspeed indicator does not respond',
                'Use attitude and engine power when airspeed looks wrong',
            ],
        },
    },
    {
        "id": 'wrong-height-1952',
        "topic": 'airplane-components',
        "year": 1952,
        "title": 'The Hill That Should Not Be There',
        "story": 'A plane descending through cloud flies into a hilltop while the crew believes they are safely above it.',
        "weather": 'Low cloud, and air pressure had dropped a lot since departure.',
        "clues": [
            'The altimeter still had the pressure setting from the departure airfield.',
            'No new pressure report was requested.',
            'The altimeter itself was working correctly.',
        ],
        "spoilers": [r"pressure setting", r"altimeter"],
        "secret": {
            "root_cause": 'Wrong altimeter pressure setting: flying into lower pressure made the altimeter read higher than the true altitude.',
            "solutions": [
                'Get the local pressure and set it on the altimeter before descending',
                'Keep a safe height margin above terrain in cloud',
                'Cross-check the setting between crew members',
            ],
        },
    },
]

BY_ID = {s["id"]: s for s in SCENARIOS}