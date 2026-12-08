"""Authored story arcs (v2): causally linked, action-driven, twist planted in advance.

Every story is a complete arc  hook -> rule -> conflict -> action -> twist -> ending
for a 30-38 s Short.  Unlike the legacy kits, every beat after the hook answers the
story-QA questions explicitly, so the critic (critic.py) can check them:

  why     what causes this beat (must follow from something already shown)
  link    how it connects to the previous beat
  stakes  why it matters to the hero right now
  adv     how it moves the story: reveal | escalate | decision | action | consequence | setup | payoff
  plant / pay   a setup that a later beat pays off (the twist must pay at least one plant)
  opt     the beat may be dropped if the narration is too long (never a plant or a payoff)

Stage directions are the same as in kits.py (loc, cast, act, emo, fx, ui, hl, sfx, env, speaker,
shot).  New physical actions: chase>x, grab>x, shove>x, pull(mark)>x, reach>x, hide, bang,
collapse, freeze.

Drafts: each story has several hook versions and, where useful, alternative twist / ending
versions ("alts").  The generator builds every combination as a separate draft, the critic
scores them all and the best one is revised and produced.
"""
from __future__ import annotations

from .kits import B

STORIES: list[dict] = []


def story(**k):
    k.setdefault("alts", {})
    STORIES.append(k)
    return k


RED, GREEN, GOLD, WHITE = "#ff3b3b", "#4cff6a", "#ffe14d", "#ffffff"

# --------------------------------------------------------------------- 1 the noon bell
story(
    id="noon_bell", theme="time", title="The Noon Bell Freezes Everyone. Except Me.",
    logline="A boy who can move during the town's daily freeze catches a thief - and the thief is the "
            "mayor who rings the bell.",
    goal="protect his mom from the thief", rule="the noon bell freezes everyone for ten seconds",
    cast=[{"id": "me"}, {"id": "mom"}, {"id": "mayor"}, {"id": "officer"}],
    hooks=[
        [B("In this town, the noon bell freezes everyone.", "hook", loc="city",
           cast=["me@center", "mom@left", "officer@far_right"], act="me:look_up", shot="push",
           hl=["freezes", "everyone"], sfx="ding"),
         B("Everyone except me.", "hook", act="me:smug", env="freeze", shot="close", hl=["except", "me"],
           fx=[{"type": "aura", "who": "me", "color": "#7fd6ff"}], sfx="bass_hit")],
        [B("In this town, when the bell rings, time stops.", "hook", loc="city",
           cast=["me@center", "mom@left", "officer@far_right"], act="me:look_up", shot="push",
           hl=["time", "stops"], sfx="ding"),
         B("But I can still move.", "hook", act="me:smug", env="freeze", shot="close", hl=["still", "move"],
           fx=[{"type": "aura", "who": "me", "color": "#7fd6ff"}], sfx="bass_hit")],
    ],
    beats=[
        B("Ten seconds nobody remembers. The mayor rings that bell himself, every day.", "rule",
          act="me:look_at>mom; mom:freeze; officer:freeze", shot="wide", hl=["nobody", "mayor"],
          why="explains the rule and who controls it", link="continues the hook", stakes="his secret power",
          adv="setup", plant="mayor_bell"),
        B("Today, someone else was moving.", "conflict",
          cast=["me@center", "mom@left", "officer@far_right", "mayor@far_left"],
          act="mayor:walk_to(left); me:surprised; mom:freeze; officer:freeze", env="freeze", shot="close",
          hl=["someone", "else"], sfx="heartbeat",
          ui=[{"type": "countdown", "seconds": 10, "until": "freeze_end",
               "keys": [["@start", 10], ["three_left", 3], ["freeze_end", 0]]}],
          why="the bell rang and a second person is not frozen", link="breaks the rule just explained",
          stakes="he is not alone any more", adv="reveal"),
        B("A man in a black suit, reaching into my mom's bag.", "conflict",
          act="mayor:reach>mom; me:angry; mom:freeze; officer:freeze", env="freeze", shot="ots", hl=["mom's", "bag"],
          why="the other mover uses the freeze to steal", link="who the moving person is",
          stakes="his mom is being robbed", adv="escalate"),
        B("I shoved him away from her.", "action", act="me:shove>mayor; mom:freeze; officer:freeze", env="freeze", shot="medium",
          hl=["shoved"], why="he protects his mom", link="reaction to the theft", stakes="mom",
          adv="decision"),
        B("He ran, and I chased him across the square.", "action",
          act="me:chase>mayor; mom:freeze; officer:freeze", env="freeze",
          shot="track", hl=["chased"], why="the thief flees after being caught", link="consequence of the shove",
          stakes="the thief gets away", adv="action"),
        B("Three seconds left.", "action", id="three_left", act="me:chase>mayor; mom:freeze; officer:freeze",
          env="freeze", shot="track",
          hl=["three"], why="the freeze is running out", link="time pressure on the chase",
          stakes="when it ends, the thief is gone", adv="escalate", opt=True),
        B("I grabbed his arm and spun him around.", "action",
          act="me:grab>mayor; mayor:startle; mom:freeze; officer:freeze",
          env="freeze", shot="close", hl=["grabbed"], why="he catches up", link="end of the chase",
          stakes="he can finally see the thief", adv="action"),
        B("It was the mayor. The man who rings the bell.", "twist",
          act="mayor:smug; me:shocked; mom:freeze; officer:freeze",
          shot="push", hl=["mayor"], sfx="bass_hit", env="freeze",
          fx=[{"type": "label", "who": "mayor", "text": "MAYOR", "color": GOLD}],
          why="the face is revealed", link="result of the grab", stakes="the most powerful man is the thief",
          adv="payoff", pay="mayor_bell"),
        B("The bell doesn't freeze the town. It lets him rob it.", "twist",
          act="me:think; mom:freeze; officer:freeze", env="freeze", shot="close",
          hl=["rob"], ui=[{"type": "stamp", "text": "THIEF", "color": RED}], sfx="sting",
          why="he understands why the bell exists", link="meaning of the reveal",
          stakes="the whole town is robbed daily", adv="reveal", pay="mayor_bell"),
        B("Then the freeze ended. Everyone saw me holding the mayor.", "ending", id="freeze_end",
          cast=["me@center", "mayor@right", "officer@far_right", "mom@left"],
          act="officer:look_at>me; mom:surprised", env="flash", shot="wide", hl=["everyone", "saw"],
          sfx="gasp_hit", why="ten seconds are over", link="the countdown ran out during the reveal",
          stakes="he looks like the attacker", adv="consequence"),
        B("He smiled and yelled, \"Arrest that boy!\"", "ending", speaker="mayor",
          act="mayor:point>me; officer:run_to>me; me:afraid", shot="low", hl=["arrest"], sfx="sting",
          env="red", why="the mayor turns the situation against him", link="uses what everyone just saw",
          stakes="he will be arrested for the truth", adv="consequence"),
    ],
)

# --------------------------------------------------------------------- 2 the price tag
story(
    id="one_dollar", theme="money", title="My Price Dropped To One Dollar",
    logline="In a town where whoever pays your price owns you, a boy whose price drops to one dollar "
            "is hunted - until he buys himself.",
    goal="not be bought by the rich man", rule="whoever pays your price owns you",
    cast=[{"id": "me"}, {"id": "friend", "ref": "max"}, {"id": "rich"}, {"id": "guard", "role": "police"}],
    hooks=[
        [B("In this town, everyone has a price above their head.", "hook", loc="city",
           cast=["me@center", "friend@right"], act="me:look_up", shot="push", hl=["price"], sfx="pop",
           fx=[{"type": "label", "who": "me", "text": "$48,000", "color": GREEN},
               {"type": "label", "who": "friend", "text": "$2", "color": RED}]),
         B("This morning, mine dropped to one dollar.", "hook", act="me:shocked", shot="close",
           fx=[{"type": "label", "who": "me", "text": "$1", "color": RED}], hl=["one", "dollar"],
           sfx="bass_hit", env="red")],
        [B("In this town, anyone can buy you.", "hook", loc="city", cast=["me@center", "friend@right"],
           act="me:look_up", shot="push", hl=["buy", "you"], sfx="pop",
           fx=[{"type": "label", "who": "me", "text": "$48,000", "color": GREEN},
               {"type": "label", "who": "friend", "text": "$2", "color": RED}]),
         B("And today, I cost one dollar.", "hook", act="me:shocked", shot="close",
           fx=[{"type": "label", "who": "me", "text": "$1", "color": RED}], hl=["one", "dollar"],
           sfx="bass_hit", env="red")],
    ],
    beats=[
        B("Whoever pays your price owns you. That's the law.", "rule", act="me:afraid", shot="medium",
          hl=["owns", "you"], ui=[{"type": "warning", "text": "PRICE: $1"}],
          why="explains why a low price is dangerous", link="what the price means", stakes="his freedom",
          adv="setup", plant="law"),
        B("All I had was one dollar in my pocket.", "rule", act="me:pick_up(coin)", shot="close",
          hl=["one", "dollar"], why="he checks what he can do", link="he reacts to his price",
          stakes="he is poor too", adv="setup", plant="coin"),
        B("Then the richest man in town saw my number.", "conflict", cast=["me@center", "friend@right", "rich@far_left"],
          act="rich:walk_to>me; rich:smug", shot="ots", hl=["richest"], sfx="heartbeat",
          why="his cheap price is visible to everyone", link="the danger of the law becomes real",
          stakes="the rich man can own him", adv="escalate"),
        B("He shouted, \"A hundred bucks to whoever catches him!\"", "conflict", speaker="rich",
          cast=["me@center", "friend@right", "rich@left", "guard@far_left"],
          act="rich:point>me; guard:look_at>me", shot="low", hl=["hundred", "catches"], sfx="sting",
          why="the rich man wants him before anyone else", link="he saw the number",
          stakes="now the whole street hunts him", adv="escalate"),
        B("I ran.", "action", act="me:run_away", shot="track", hl=["ran"],
          why="everyone wants the reward", link="reaction to the bounty", stakes="being caught",
          adv="decision"),
        B("The guard chased me all the way to the park.", "action", loc="park",
          cast=["me@door", "guard@back", "friend@fountain"], act="guard:chase>me", shot="track",
          hl=["chased"], why="the bounty", link="continues the escape", stakes="he is getting caught",
          adv="action"),
        B("My best friend grabbed my arm. I thought he was saving me.", "action",
          act="friend:grab>me; me:happy", shot="medium", hl=["best", "friend"], sfx="grab",
          why="the friend sees him", link="he ran towards his friend for help", stakes="hope",
          adv="action"),
        B("He was holding me for the reward.", "action", act="friend:smug; me:shocked",
          cast=["me@center", "friend@right", "rich@left"], shot="close", hl=["reward"], sfx="bass_hit",
          why="a hundred bucks is a lot for a two dollar kid", link="the reward from the bounty",
          stakes="betrayed by his best friend", adv="reveal"),
        B("The rich man held out his dollar.", "twist", act="rich:give(coin)>me; me:afraid", shot="ots",
          hl=["dollar"], sfx="heartbeat", why="he came to pay the price", link="the friend held him still",
          stakes="one second from being owned", adv="escalate"),
        B("So I paid first. I bought myself.", "twist", act="me:pick_up(coin); me:determined", shot="push",
          hl=["bought", "myself"], sfx="cash", env="golden",
          fx=[{"type": "label", "who": "me", "text": "SOLD", "color": GOLD}],
          ui=[{"type": "status", "label": "OWNER", "value": "ME", "color": GREEN}],
          why="the law says whoever pays owns you - it never says someone else",
          link="uses the coin from his pocket", stakes="now nobody can ever buy him", adv="payoff",
          pay="coin,law"),
        B("Then I looked at my best friend's price. Two dollars.", "ending", act="me:look_at>friend; friend:afraid",
          shot="close", hl=["two", "dollars"],
          fx=[{"type": "label", "who": "friend", "text": "$2", "color": RED}], sfx="sting",
          why="he wonders how cheap his traitor friend is", link="the friend who sold him",
          stakes="justice for the betrayal", adv="consequence", pay="law"),
        B("And the rich man had a hundred bucks left.", "ending", act="rich:smug; rich:walk_to>friend",
          shot="low", hl=["hundred"], sfx="cash",
          why="the bounty money is still in the rich man's hand", link="cheap friend + leftover money",
          stakes="the betrayer is next", adv="consequence"),
    ],
)

# --------------------------------------------------------------------- 3 the scream
story(
    id="only_listener", theme="secrets", title="Only The Person You Love Most Hears You Scream",
    logline="A boy hears a scream meant for the person someone loves most, follows it to the old prison "
            "and finds the grandpa everyone said was dead.",
    goal="find out who is screaming for him", rule="only the person you love most hears your scream",
    cast=[{"id": "me"}, {"id": "mom"}, {"id": "sister"}, {"id": "guard", "role": "police"}, {"id": "grandpa"}],
    hooks=[
        [B("In this town, when you scream, only one person hears it.", "hook", loc="bedroom",
           cast=["me@bed"], act="me:wake_up", shot="push", hl=["only", "one"], sfx="gasp_hit", env="dark"),
         B("The person you love most.", "hook", act="me:afraid", shot="close", hl=["love", "most"],
           sfx="heartbeat", env="dark")],
        [B("In this town, your scream only reaches the one you love most.", "hook", loc="bedroom",
           cast=["me@bed"], act="me:wake_up; me:afraid", shot="push", hl=["love", "most"], sfx="gasp_hit",
           env="dark")],
    ],
    beats=[
        B("Last night, someone screamed my name inside my head.", "conflict", act="me:scared",
          shot="close", hl=["my", "name"], sfx="heartbeat", env="dark",
          why="somebody who loves him most is in danger", link="the rule in action", stakes="someone needs him",
          adv="reveal"),
        B("But my whole family was home, asleep. Mom, my sister. That's everyone.", "conflict",
          loc="living_room", cast=["me@door", "mom@sit_sofa", "sister@sit_sofa2"],
          act="me:look_around; mom:sleepy; sister:sleepy", shot="wide", hl=["everyone"],
          why="he checks who it could be", link="looking for the screamer", stakes="nobody is missing",
          adv="setup", plant="family"),
        B("I followed it outside. Louder with every step, but weaker every minute.", "action", loc="city",
          cast=["me@door"], act="me:run_to(far_right)", shot="track", hl=["louder"], env="dark",
          why="the sound has a direction", link="nobody at home screamed",
          stakes="whoever it is is running out of strength", adv="action", plant="louder"),
        B("It led me straight to the old prison.", "action", loc="prison", cast=["me@door", "guard@guard"],
          act="me:run_to(center)", shot="wide", hl=["prison"], sfx="door_creak",
          why="the scream comes from there", link="follows the sound", stakes="a dangerous place",
          adv="escalate"),
        B("The guard yelled at me to stop. I didn't.", "action", act="guard:chase>me; me:run_to(cell_bars)",
          shot="track", hl=["stop"], sfx="alarm", env="alarm",
          why="kids are not allowed in", link="he enters anyway", stakes="getting caught", adv="decision"),
        B("The scream was coming from the last cell.", "action", cast=["me@cell_bars", "guard@far_left", "grandpa@cell"],
          act="me:bang; grandpa:scared", shot="medium", hl=["last", "cell"], sfx="impact",
          why="it was loudest there", link="the sound gets louder near the cells", stakes="he found the source",
          adv="payoff", pay="louder"),
        B("An old man was gripping the bars, screaming my name.", "twist", act="grandpa:reach>me",
          shot="close", hl=["old", "man"], sfx="heartbeat",
          why="he is the one who screamed", link="who is in the cell", stakes="a stranger knows his name",
          adv="reveal"),
        B("My grandpa. The one they said died before I was born.", "twist", act="me:shocked; grandpa:cry",
          shot="push", hl=["grandpa", "died"], sfx="bass_hit",
          fx=[{"type": "label", "who": "grandpa", "text": "GRANDPA", "color": GOLD}],
          why="the only person who loves him most and isn't at home", link="family was all at home",
          stakes="his family lied to him", adv="payoff", pay="family"),
        B("He grabbed my hand and whispered, \"They lied to both of us.\"", "ending", speaker="grandpa",
          act="grandpa:grab>me", shot="close", hl=["lied"], sfx="grab",
          why="he finally reached his grandson", link="the reunion", stakes="a conspiracy", adv="consequence"),
        B("Behind me, the guard locked the door.", "ending", act="guard:walk_to(door); me:afraid",
          shot="low", hl=["locked"], sfx="door_slam", env="dark",
          why="the guard caught up", link="the chase from earlier", stakes="now he is trapped too",
          adv="consequence"),
    ],
)

# --------------------------------------------------------------------- 4 the health bar
story(
    id="health_hug", theme="numbers above heads", title="A Hug Gives Your Health Away... Right?",
    logline="A boy hugs his dying mom every night to give her his health - until he learns hugs take "
            "health, and that he has been draining her.",
    goal="save his mom", rule="everyone believes a hug passes your health to the one you hug",
    cast=[{"id": "me"}, {"id": "mom"}, {"id": "doctor"}],
    hooks=[
        [B("In this town, everyone has a health bar above their head.", "hook", loc="hospital",
           cast=["me@bedside", "mom@lie_bed"], act="me:look_at>mom", shot="push", hl=["health"], sfx="pop",
           fx=[{"type": "label", "who": "me", "text": "100%", "color": GREEN}]),
         B("My mom's was almost empty.", "hook", act="me:sad", shot="close", hl=["almost", "empty"],
           fx=[{"type": "label", "who": "mom", "text": "9%", "color": RED}], sfx="heartbeat")],
        [B("In this town, you can see how much life someone has left.", "hook", loc="hospital",
           cast=["me@bedside", "mom@lie_bed"], act="me:look_at>mom", shot="push", hl=["life"], sfx="pop",
           fx=[{"type": "label", "who": "me", "text": "100%", "color": GREEN}]),
         B("My mom had nine percent.", "hook", act="me:sad", shot="close", hl=["nine", "percent"],
           fx=[{"type": "label", "who": "mom", "text": "9%", "color": RED}], sfx="heartbeat")],
    ],
    beats=[
        B("Everyone knows a hug gives your health to the person you hug.", "rule", act="me:think",
          shot="medium", hl=["hug", "gives"], why="explains how he thinks he can help",
          link="his mom is dying", stakes="he can save her", adv="setup", plant="hug_rule"),
        B("So I hugged her every night. Hers kept dropping. Mine stayed full.", "conflict",
          act="me:hug>mom", shot="close", hl=["dropping", "full"],
          why="he wants to save her", link="uses the rule", stakes="it is not working", adv="setup",
          plant="mine_full"),
        B("Tonight, the doctor said she won't last till morning.", "conflict",
          cast=["me@bedside", "mom@lie_bed", "doctor@door"], act="doctor:shake_head; me:cry",
          shot="ots", hl=["morning"], sfx="sting", ui=[{"type": "warning", "text": "5% LEFT"}],
          why="her bar keeps falling", link="his hugs did not help", stakes="she will die tonight",
          adv="escalate"),
        B("I ran out to find anyone with health to spare.", "action", act="me:run_to(door)", shot="track",
          hl=["anyone"], why="he wants more health for her", link="reaction to the doctor",
          stakes="time is running out", adv="decision", opt=True),
        B("Then I caught the doctor hugging her.", "action", cast=["me@door", "mom@lie_bed", "doctor@bedside"],
          act="doctor:hug>mom; me:surprised", shot="wide", hl=["doctor"], sfx="door_creak",
          why="the doctor is alone with her", link="he comes back into the room", stakes="something is wrong",
          adv="reveal"),
        B("His bar went up. Hers went down.", "action", act="me:shocked", shot="close", hl=["up", "down"],
          fx=[{"type": "label", "who": "doctor", "text": "100%", "color": GREEN},
              {"type": "label", "who": "mom", "text": "3%", "color": RED}], sfx="heartbeat",
          why="the hug moves health the other way", link="what the hug does", stakes="the doctor is killing her",
          adv="reveal"),
        B("I shoved him off her bed.", "action", act="me:shove>doctor", shot="medium", hl=["shoved"],
          why="he protects his mom", link="he saw the bars", stakes="mom", adv="action"),
        B("He grabbed my arm. \"You've been doing the same thing.\"", "twist", speaker="doctor",
          act="doctor:grab>me; me:afraid", shot="close", hl=["same", "thing"], sfx="grab",
          why="the doctor knows the truth", link="answers the shove", stakes="guilt", adv="reveal"),
        B("Hugs don't give health. They take it.", "twist", act="me:shocked", shot="push", hl=["take"],
          sfx="bass_hit", env="red", why="the rule everybody believes is wrong", link="explains both bars",
          stakes="he was the one draining her", adv="payoff", pay="hug_rule"),
        B("That's why mine was always full.", "twist", act="me:collapse", shot="close", hl=["always", "full"],
          sfx="sad", why="every hug took from her", link="his bar never dropped", stakes="guilt",
          adv="payoff", pay="mine_full"),
        B("So I asked my mom to hug me back.", "ending", act="me:hug>mom; mom:happy", shot="medium", hl=["hug", "me"],
          why="if hugs take, she has to hug him", link="uses the real rule", stakes="saving her",
          adv="decision"),
        B("Her bar filled up. Mine started blinking.", "ending", act="me:smile", shot="close",
          hl=["blinking"], fx=[{"type": "label", "who": "mom", "text": "100%", "color": GREEN},
                               {"type": "label", "who": "me", "text": "8%", "color": RED}],
          sfx="heartbeat", env="dark", why="she took his health", link="the hug",
          stakes="he traded his life for hers", adv="consequence"),
    ],
)

# --------------------------------------------------------------------- 5 four o'clock
story(
    id="four_oclock", theme="school", title="The School Locks At Four. Nobody Inside Comes Out.",
    logline="Locked in by his teacher a minute before the school seals itself, a boy breaks out - and "
            "learns the lock was keeping something out.",
    goal="get out before four", rule="the school locks itself at four, and kids still there vanish",
    cast=[{"id": "me"}, {"id": "teacher"}, {"id": "leo", "ref": "max"}],
    hooks=[
        [B("In this town, the school locks itself at four o'clock.", "hook", loc="school",
           cast=["me@center"], act="me:look_up", shot="push", hl=["four"], sfx="tick",
           ui=[{"type": "status", "label": "TIME", "value": "3:58", "color": RED}]),
         B("Anyone still inside never comes out.", "hook", act="me:afraid", shot="close",
           hl=["never"], sfx="bass_hit", env="dark")],
        [B("In this town, if you're in school after four, you're gone.", "hook", loc="school",
           cast=["me@center"], act="me:look_up; me:afraid", shot="push", hl=["after", "four"], sfx="bass_hit",
           ui=[{"type": "status", "label": "TIME", "value": "3:58", "color": RED}])],
    ],
    beats=[
        B("Last year, a kid named Leo stayed past four. He was never seen again.", "rule",
          act="me:look_at>lockers", shot="wide", hl=["Leo"],
          fx=[{"type": "hologram", "text": "MISSING: LEO", "pos_mark": "lockers", "color": RED}],
          why="proof that the rule is real", link="explains 'never comes out'", stakes="it could happen to him",
          adv="setup", plant="leo"),
        B("Today, my teacher kept me after class.", "conflict", loc="classroom",
          cast=["me@sit_desk2", "teacher@teacher"], act="teacher:talk>me", shot="ots", hl=["kept"],
          why="she wants him to stay", link="it is almost four", stakes="he will be late", adv="escalate"),
        B("At three fifty-nine, she walked out and locked me in.", "conflict",
          act="teacher:walk_to(door); me:stand_up; me:shocked", shot="medium", hl=["locked"],
          sfx="door_slam", ui=[{"type": "countdown", "seconds": 60, "hold": 4}],
          why="she wants him inside at four", link="the detention", stakes="he will vanish like Leo",
          adv="escalate"),
        B("I kicked that door until it broke.", "action", act="me:run_to(door); me:bang", shot="close",
          hl=["kicked"], sfx="impact", why="he must get out", link="the locked door", stakes="the clock",
          adv="decision"),
        B("I sprinted down the hallway as the lights died.", "action", loc="school",
          cast=["me@back"], act="me:run_to(front)", shot="track", hl=["sprinted"], env="dark",
          why="the school is shutting down", link="he broke out", stakes="seconds left", adv="action"),
        B("The front doors were already closing.", "action", act="me:run_to(door)", shot="low",
          hl=["closing"], sfx="riser", why="it is four", link="end of the hallway", stakes="last chance",
          adv="escalate", opt=True),
        B("I dove through the gap with one second left.", "action", act="me:jump", shot="medium",
          hl=["one", "second"], sfx="door_slam", why="the only way out", link="the closing doors",
          stakes="he made it", adv="action"),
        B("Inside, my teacher was screaming at me to come back.", "twist", loc="city",
          cast=["me@street", "teacher@door"], act="teacher:bang; me:confused", shot="ots", hl=["come", "back"],
          why="she is inside the locked school", link="she locked him in on purpose", stakes="why would she",
          adv="reveal"),
        B("The lock doesn't keep kids in. It keeps something out.", "twist",
          act="me:shocked", shot="push", hl=["keep", "out"], sfx="bass_hit", env="red",
          why="she was protecting him", link="explains her scream", stakes="he is outside now", adv="payoff"),
        B("Leo didn't vanish inside. He left.", "twist", act="me:afraid", shot="close", hl=["left"],
          why="the rumor was backwards", link="the missing poster", stakes="he did the same", adv="payoff",
          pay="leo"),
        B("Then a voice behind me said, \"Hi. I'm Leo.\"", "ending", cast=["me@street", "leo@back"],
          speaker="leo", act="leo:wave>me; me:scared", shot="reveal", hl=["Leo"], sfx="sting", env="dark",
          why="whatever is outside found him", link="Leo left the school too", stakes="he is not alone out here",
          adv="consequence", pay="leo"),
    ],
)

# --------------------------------------------------------------------- 6 the mark
story(
    id="the_mark", theme="friendship", title="Tag Someone By Midnight Or Everyone Forgets You",
    logline="A boy marked to be forgotten must tag someone by midnight; his best friend takes the mark "
            "for him - because he was forgotten once before.",
    goal="pass the mark on before midnight", rule="the marked kid must tag someone by midnight or be forgotten",
    cast=[{"id": "me"}, {"id": "mom"}, {"id": "friend", "ref": "max", "name": "Max"}, {"id": "bully"}],
    hooks=[
        [B("In this town, one kid every year gets the mark.", "hook", loc="bedroom", cast=["me@bed"],
           act="me:wake_up", shot="push", hl=["mark"], sfx="pop"),
         B("This year, it was me.", "hook", act="me:shocked", shot="close", hl=["me"], sfx="bass_hit",
           fx=[{"type": "label", "who": "me", "text": "X", "color": RED}], env="red")],
        [B("In this town, if you get the mark, you have one day.", "hook", loc="bedroom", cast=["me@bed"],
           act="me:wake_up; me:shocked", shot="push", hl=["mark", "one", "day"], sfx="bass_hit",
           fx=[{"type": "label", "who": "me", "text": "X", "color": RED}])],
    ],
    beats=[
        B("Tag someone by midnight, or the whole town forgets you exist.", "rule", act="me:afraid",
          shot="medium", hl=["midnight", "forgets"], why="explains the mark", link="the X above him",
          stakes="being erased", adv="setup", plant="forget"),
        B("By dinner, my own mom asked who I was.", "conflict", loc="living_room",
          cast=["me@center", "mom@sit_sofa"], act="mom:confused; me:cry", shot="ots", hl=["who", "I", "was"],
          sfx="sad", why="the forgetting has started", link="the rule is real", stakes="his own mother",
          adv="escalate"),
        B("Only my best friend Max still knew me. He moved here two years ago.", "conflict",
          cast=["me@center", "friend@door"], act="friend:walk_to>me; friend:hug>me", shot="medium",
          hl=["Max", "two", "years"], why="Max is somehow immune", link="contrast with mom",
          stakes="his only ally", adv="setup", plant="max_new"),
        B("One minute to midnight, I ran to the playground.", "action", loc="playground",
          cast=["me@door", "bully@slide", "friend@swing"], act="me:run_to(center)", shot="track",
          hl=["anyone"], ui=[{"type": "countdown", "seconds": 60, "hold": 3}],
          why="he must tag someone", link="decides to fight back", stakes="one minute left", adv="decision"),
        B("I chased the bully past the slide.", "action", act="me:chase>bully", shot="track",
          hl=["chased"], why="he picks someone who deserves it", link="the hunt", stakes="the clock",
          adv="action"),
        B("I reached for his back.", "action", act="me:reach>bully; bully:scared", shot="close",
          hl=["reached"], sfx="whoosh_short", why="he finally caught up", link="end of the chase",
          stakes="one touch", adv="action", opt=True),
        B("But Max jumped in front, and I tagged him instead.", "twist",
          act="friend:run_to>me; me:grab>friend", shot="medium", hl=["Max", "instead"], sfx="impact",
          why="Max chose to take the mark", link="interrupts the tag", stakes="his best friend", adv="reveal"),
        B("The mark jumped onto his head.", "twist", act="friend:smile; me:shocked", shot="close",
          hl=["jumped"], sfx="glitch",
          fx=[{"type": "label", "who": "friend", "text": "X", "color": RED},
              {"type": "label", "who": "me", "text": "", "color": WHITE}],
          why="the tag passes the mark", link="the rule", stakes="Max will be forgotten", adv="consequence"),
        B("Max never moved here. He had the mark two years ago. We forgot him.", "twist",
          act="me:think", shot="push", hl=["never", "forgot"], sfx="bass_hit", env="glitch",
          why="that is why he remembered", link="explains why Max was immune",
          stakes="he gave this up twice", adv="payoff", pay="max_new,forget"),
        B("He smiled and said, \"It's okay. I'm used to it.\"", "ending", speaker="friend",
          act="friend:sad", shot="close", hl=["used", "to", "it"],
          why="he is saying goodbye", link="his choice", stakes="losing him", adv="consequence"),
        B("And right then, I started forgetting his name.", "ending", act="me:confused",
          shot="medium", hl=["forgetting"], env="glitch", sfx="sad",
          why="midnight passed with him marked", link="the rule again", stakes="loss", adv="consequence",
          pay="forget"),
    ],
)

# --------------------------------------------------------------------- 7 hand in hand
story(
    id="hand_in_hand", theme="strange laws", title="Police Can't Arrest You While You Hold Hands",
    logline="Hunted for a robbery he didn't commit, a boy grabs a stranger's hand to become untouchable "
            "- and she turns out to be the robber who needed someone to frame.",
    goal="not be arrested for a crime he didn't commit", rule="nobody can be arrested while holding a hand",
    cast=[{"id": "me"}, {"id": "girl", "ref": "lily"}, {"id": "officer"}, {"id": "guard", "role": "police"}],
    hooks=[
        [B("In this town, you can't be arrested while you hold someone's hand.", "hook", loc="city",
           cast=["me@center", "officer@far_left"], act="me:look_at>officer", shot="push", hl=["arrested", "hand"],
           sfx="pop")],
        [B("In this town, holding hands makes you untouchable.", "hook", loc="city",
           cast=["me@center", "officer@far_left"], act="me:look_at>officer", shot="push", hl=["untouchable"],
           sfx="pop"),
         B("Even the police can't arrest you.", "hook", act="officer:angry", shot="close", hl=["police"],
           sfx="bass_hit")],
    ],
    beats=[
        B("So everyone walks around holding hands. Being alone is dangerous.", "rule", act="me:afraid",
          shot="wide", hl=["alone"], why="the logical result of the law", link="explains the rule",
          stakes="he is alone", adv="setup", plant="hands"),
        B("This morning, a kid my age robbed the bank.", "conflict", act="me:surprised", shot="medium",
          hl=["robbed"], ui=[{"type": "warning", "text": "BANK ROBBED"}], sfx="alarm", env="alarm",
          why="sets up the crime", link="police are looking for a kid", stakes="he looks like a suspect",
          adv="setup", plant="robber"),
        B("And I was the only kid walking alone.", "conflict", cast=["me@center", "officer@left", "guard@far_left"],
          act="officer:point>me; me:afraid", shot="ots", hl=["only", "alone"], sfx="sting",
          why="alone means arrestable", link="the robbery + the hand rule", stakes="arrest", adv="escalate"),
        B("Two officers ran at me.", "action", act="officer:chase>me; guard:run_to>me", shot="track",
          hl=["ran"], why="they need a suspect", link="he was alone", stakes="arrest", adv="action"),
        B("I sprinted into the park, looking for any free hand.", "action", loc="park",
          cast=["me@door", "girl@fountain", "officer@back"], act="me:run_to(center)", shot="track",
          hl=["free", "hand"], why="a hand makes him safe", link="uses the rule", stakes="escape",
          adv="decision"),
        B("A girl reached out. I grabbed it.", "action", act="girl:reach>me; me:grab>girl", shot="close",
          hl=["grabbed"], sfx="grab", why="she offers help", link="the free hand he needed",
          stakes="saved", adv="action"),
        B("The officers stopped, one step away.", "action", cast=["me@center", "girl@right", "officer@left", "guard@far_left"],
          act="officer:angry; guard:angry", shot="wide", hl=["stopped"], sfx="impact",
          why="the law protects him", link="he holds a hand", stakes="safe for now", adv="consequence"),
        B("Then she whispered, \"Thanks. Hold this for me.\"", "twist", speaker="girl",
          act="girl:give(money)>me", shot="close", hl=["hold", "this"], sfx="heartbeat",
          why="she planned to use him", link="she still holds his hand", stakes="what is she giving him",
          adv="reveal"),
        B("A bag full of bank money. Then she let go.", "twist", act="me:shocked; girl:smug", shot="push",
          hl=["bank", "money"], sfx="bass_hit", env="red",
          why="she is the robber and needed someone to frame", link="the robbery this morning",
          stakes="evidence in his hand", adv="payoff", pay="robber"),
        B("The officers grabbed me.", "ending", act="officer:grab>me; me:afraid", shot="medium",
          hl=["grabbed"], sfx="impact", why="he is alone now and holds the money", link="she let go",
          stakes="arrested for her crime", adv="consequence", pay="hands"),
        B("And she walked away, holding someone else's hand.", "ending", act="girl:walk_to(far_right); girl:smug",
          shot="wide", hl=["someone", "else's"], sfx="sting",
          why="she uses the same trick again", link="the hand rule", stakes="the next victim", adv="consequence",
          pay="hands"),
    ],
)

ACTION_WORDS = {"run", "ran", "chase", "chased", "grab", "grabbed", "shove", "shoved", "sprinted", "dove",
                "kicked", "jumped", "reached", "escape", "hid", "pulled", "followed", "fled", "caught"}


# --------------------------------------------------------------------- V3 library
# V3 stories (absurd visible rules) and stories added later by /town (data/stories/*.json, same format
# as the dicts above: id, theme, categories, title, logline, goal, rule, cast, hooks, beats, pitch).
from . import stories_v3  # noqa: E402,F401  (registers its stories in STORIES)


DIRECTED: list = []     # data/stories/*.json with "direction" (no hooks/beats variants for the planner)


def _load_json_library():
    import json
    from pathlib import Path
    d = Path(__file__).resolve().parents[2] / "data" / "stories"
    if not d.exists():
        return
    known = {s["id"] for s in STORIES}
    for fp in sorted(d.glob("*.json")):
        try:
            st = json.loads(fp.read_text(encoding="utf-8"))
        except Exception as e:      # a broken file must not stop the generator
            import logging
            logging.getLogger("stories").warning("cannot read %s: %s", fp.name, e)
            continue
        if st.get("direction"):      # hand-directed film (direct/scripts): produced with --story only
            DIRECTED.append(st)
            continue
        if st.get("id") and st["id"] not in known:
            st.setdefault("alts", {})
            st["source_file"] = fp.name
            STORIES.append(st)
            known.add(st["id"])


_load_json_library()
