import pytest
from sonar_world import SonarWorld


@pytest.mark.parametrize('coords,delivered', [
    ('4 3 3 3 2 3 1 3', True),  # straight
    ('4 3 3 3 3 4 2 4', False),  # bent at split boundary
    ('2 3 1 3 0 3 12 3', True), # wrapped
])
def test_engine_newborn_receives_u64_before_first_reply(coords, delivered):
    world = SonarWorld(f'MAP 13 7\nTILE_COUNT 0\nEDGE_COUNT 0\nDRAGON_COUNT 2\nDRAGON 0 4 {coords}\nDRAGON 1 2 10 1 11 1\n')
    world.run(lambda i, r, text: 'SPLIT 2\nSONAR W 18446744073709551615' if i == 0 else '')
    assert world.inbox(2) == ([2**64 - 1] if delivered else [])


def test_engine_fatal_action_suppresses_sonar():
    world = SonarWorld('MAP 13 7\nTILE_COUNT 0\nEDGE_COUNT 0\nDRAGON_COUNT 2\nDRAGON 0 4 4 3 3 3 2 3 1 3\nDRAGON 1 2 10 3 11 3\n')
    world.run(lambda i, r, text: 'MOVE W\nSONAR E 42' if i == 0 else '')
    assert world.inbox(1) == []


def test_full_turn_receives_once_and_flushes_after_prediction(monkeypatch):
    import main
    import sonar
    import hyperparameters as hp
    from helper import Game
    from test_sonar_receive import world
    import enemy_length
    ct,m,body,son=world(now=450)
    monkeypatch.setattr(hp,'SONAR_MERGE',True)
    main.ct,main.game,main.m,main.body,main.sonar,main.enemies=ct,Game(20,20,10),m,body,son,enemy_length.enemies
    main.game.round_num=450
    main.first_turn=False
    main.play_turn()
    assert ct.sonar_reads==1
    msgs=[line for line in ct.sent if line.startswith('SONAR')]
    assert len(msgs)==4
    assert len({line.split()[1] for line in msgs})==4
    packets=[sonar.decode(int(line.split()[2]),450,10,20,20) for line in msgs]
    assert all(p.data['head']==son._tile(body.predicted[-1]) for p in packets)


@pytest.mark.parametrize('direction,coords', [
    ('N','4 3 4 4 4 5 4 6'),('E','4 3 3 3 2 3 1 3'),
    ('S','4 3 4 2 4 1 4 0'),('W','4 3 5 3 6 3 7 3')])
def test_engine_all_split_headings_and_last_write_wins(direction,coords):
    rear=dict(N='S',E='W',S='N',W='E')[direction]
    world=SonarWorld(f'MAP 13 7\nTILE_COUNT 0\nEDGE_COUNT 0\nDRAGON_COUNT 2\nDRAGON 0 4 {coords}\nDRAGON 1 2 10 1 11 1\n')
    world.run(lambda i,r,text:f'SPLIT 2\nSONAR {rear} 123\nSONAR {rear} 456' if i==0 else '')
    assert world.inbox(2)==[456]


def test_engine_same_round_and_next_round_delivery():
    world=SonarWorld('MAP 13 7\nTILE_COUNT 0\nEDGE_COUNT 0\nDRAGON_COUNT 3\nDRAGON 0 4 4 3 3 3 2 3 1 3\nDRAGON 0 4 10 3 11 3 12 3 0 3\nDRAGON 1 2 8 0 9 0\n')
    def commands(i,r,text):
        if i==2 and r==0:return 'MOVE S'
        if r==0:return 'SPLIT 2\nSONAR E 123' if i==0 else ('SPLIT 2\nSONAR W 456' if i==1 else '')
        return ''
    world.run(commands)
    assert world.inbox(1)==[123]
    assert world.inbox(0,1)==[456]


def test_engine_portal_crossing_split_boundary_receives_u64():
    world=SonarWorld('MAP 13 7\nTILE_COUNT 0\nEDGE_COUNT 2\nEDGE 103 2 42\nEDGE 107 2 42\nDRAGON_COUNT 2\nDRAGON 0 6 4 3 3 3 2 3 1 3 0 3 12 3\nDRAGON 1 2 8 0 9 0\n')
    def commands(i,r,text):
        if i==0:
            if r<2:return 'MOVE E'
            if r==2:return 'SPLIT 4\nSONAR W 18446744073709551615'
        if i==1 and r<2:return 'MOVE S'
        return ''
    world.run(commands)
    assert world.inbox(2,2)==[2**64-1]


@pytest.mark.parametrize('kelp,expected',[(False,[123]),(True,[])])
def test_engine_ray_wrap_and_kelp(kelp,expected):
    edges='EDGE_COUNT 1\nEDGE 85 1 -1\n' if kelp else 'EDGE_COUNT 0\n'
    # Sender at x=1 fires west around the wrap; kelp is north of (1,3),
    # so use a northward move then a west ray on y=2 with the blocking edge there.
    if kelp:edges='EDGE_COUNT 1\nEDGE 71 1 -1\n'
    world=SonarWorld('MAP 13 7\nTILE_COUNT 0\n'+edges+'DRAGON_COUNT 2\nDRAGON 0 2 1 3 2 3\nDRAGON 1 2 11 2 10 2\n')
    world.run(lambda i,r,text:'MOVE N\nSONAR W 123' if i==0 else '')
    assert world.inbox(1)==expected


@pytest.mark.parametrize('mask',range(32))
def test_feature_combinations_have_one_sender_and_a_legal_fallback(monkeypatch,mask):
    import main,enemy_length
    import hyperparameters as hp
    from helper import Game
    from test_sonar_receive import world
    flags=('SONAR_STATIC','SONAR_CHILDREN','SONAR_PORTALS','SONAR_ATTACKERS','SONAR_MERGE')
    for i,name in enumerate(flags):monkeypatch.setattr(hp,name,bool(mask&(1<<i)))
    ct,m,b,son=world(now=450)
    main.ct,main.game,main.m,main.body,main.sonar,main.enemies=ct,Game(20,20,10),m,b,son,enemy_length.enemies
    main.game.round_num=450;main.first_turn=True
    main.play_turn()
    assert any(line.startswith(('MOVE','SPLIT')) for line in ct.sent)
    directions=[line.split()[1] for line in ct.sent if line.startswith('SONAR')]
    assert len(directions)==len(set(directions))<=4
    assert ct.sonar_reads==1


def test_round_zero_real_loop_uses_budgeted_startup_fallback():
    import main,enemy_length
    from helper import Game
    from test_sonar_receive import world
    ct,m,b,son=world(now=0)
    ct.pearls.add((7,5))
    main.ct,main.game,main.m,main.body,main.sonar,main.enemies=ct,Game(20,20,10),m,b,son,enemy_length.enemies
    main.game.round_num=0;main.first_turn=True
    main.play_turn()
    assert ct.sent==['MOVE N']
    assert main.first_turn is False
