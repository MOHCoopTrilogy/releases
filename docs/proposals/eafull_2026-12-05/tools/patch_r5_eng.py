"""eafull r5 engine patch (EA FIDELITY C317): a cover leash apart from the chase leash.
Actor::m_fCoverLeash / m_vCoverHome (script: coverleash, coverhome). When coverleash > 0, PathSearch::FindPotentialCover
and the sniper-node search keep their candidates within it of coverhome instead of the leash round m_vHome."""
import re

E = r"H:\hzm_work\eafull\eng\code\fgame"


def patch(fn, pairs):
    p = E + "\\" + fn
    s = open(p, encoding="utf-8", newline="").read()
    for a, b in pairs:
        done = False
        for nl in ("\n", "\r\n"):
            aa, bb = a.replace("\n", nl), b.replace("\n", nl)
            if s.count(aa) == 1:
                s = s.replace(aa, bb)
                done = True
                break
        if not done:
            raise SystemExit("%s: no unique match for %r" % (fn, a[:70]))
    open(p, "w", encoding="utf-8", newline="").write(s)


patch("actor.h", [
    ("""    /* square of maximum distance actor will wander from its leash home */
    float m_fLeashSquared;
""", """    /* square of maximum distance actor will wander from its leash home */
    float m_fLeashSquared;
    // [eafull r5, EA FIDELITY C317] HZM: the disc's objective leash limits only where a soldier picks cover, not how
    // far he chases. coverleash > 0: cover / sniper candidates within it of m_vCoverHome. Not archived (0 = off).
    float  m_fCoverLeash;
    float  m_fCoverLeashSquared;
    Vector m_vCoverHome;
"""),
    ("""    void           EventSetLeash(Event *ev);
""", """    void           EventSetLeash(Event *ev);
    void EventGetCoverLeash(Event *ev);
    void EventSetCoverLeash(Event *ev);
    void EventGetCoverHome(Event *ev);
    void EventSetCoverHome(Event *ev);
"""),
])

patch("actor.cpp", [
    ("""Event EV_Actor_SetLeash2
(
""", """// [eafull r5, EA FIDELITY C317] HZM cover leash
Event EV_Actor_GetCoverLeash
(
    "coverleash",
    EV_DEFAULT,
    NULL,
    NULL,
    "HZM: gets the distance from coverhome within which the AI picks cover (0 = the leash)",
    EV_GETTER
);
Event EV_Actor_SetCoverLeash
(
    "coverleash",
    EV_DEFAULT,
    "f",
    "distance",
    "HZM: sets the distance from coverhome within which the AI picks cover (0 = the leash)",
    EV_SETTER
);
Event EV_Actor_GetCoverHome
(
    "coverhome",
    EV_DEFAULT,
    NULL,
    NULL,
    "HZM: gets the centre of the cover leash",
    EV_GETTER
);
Event EV_Actor_SetCoverHome
(
    "coverhome",
    EV_DEFAULT,
    "v",
    "origin",
    "HZM: sets the centre of the cover leash",
    EV_SETTER
);
Event EV_Actor_SetLeash2
(
"""),
    ("""    {&EV_Actor_SetLeash2,                     &Actor::EventSetLeash                     },
""", """    {&EV_Actor_SetLeash2,                     &Actor::EventSetLeash                     },
    {&EV_Actor_GetCoverLeash,                 &Actor::EventGetCoverLeash                },
    {&EV_Actor_SetCoverLeash,                 &Actor::EventSetCoverLeash                },
    {&EV_Actor_GetCoverHome,                  &Actor::EventGetCoverHome                 },
    {&EV_Actor_SetCoverHome,                  &Actor::EventSetCoverHome                 },
"""),
    ("""    m_fLeash              = 512;
    m_fLeashSquared       = Square(m_fLeash);
""", """    m_fLeash              = 512;
    m_fLeashSquared       = Square(m_fLeash);
    m_fCoverLeash         = 0;
    m_fCoverLeashSquared  = 0;
    m_vCoverHome          = vec_zero;
"""),
    ("""void Actor::EventSetLeash(Event *ev)
{
""", """void Actor::EventGetCoverLeash(Event *ev)
{
    ev->AddFloat(m_fCoverLeash);
}

void Actor::EventSetCoverLeash(Event *ev)
{
    m_fCoverLeash        = ev->GetFloat(1);
    m_fCoverLeashSquared = m_fCoverLeash > 0 ? Square(m_fCoverLeash) : 0;
}

void Actor::EventGetCoverHome(Event *ev)
{
    ev->AddVector(m_vCoverHome);
}

void Actor::EventSetCoverHome(Event *ev)
{
    m_vCoverHome = ev->GetVector(1);
}

void Actor::EventSetLeash(Event *ev)
{
"""),
])

patch("navigate.cpp", [
    ("""        delta = node->origin - pActor->m_vHome;
        if (delta.lengthSquared() > pActor->m_fLeashSquared) {
            continue;
        }
""", """        // [eafull r5, EA FIDELITY C317] HZM: the cover leash when set
        if (pActor->m_fCoverLeashSquared > 0) {
            delta = node->origin - pActor->m_vCoverHome;
            if (delta.lengthSquared() > pActor->m_fCoverLeashSquared) {
                continue;
            }
        } else {
            delta = node->origin - pActor->m_vHome;
            if (delta.lengthSquared() > pActor->m_fLeashSquared) {
                continue;
            }
        }
"""),
    ("""        delta = pNode->origin - pSelf->m_vHome;

        if (delta.lengthSquared() > pSelf->m_fLeashSquared) {
            continue;
        }
""", """        // [eafull r5, EA FIDELITY C317] HZM: the cover leash when set
        if (pSelf->m_fCoverLeashSquared > 0) {
            delta = pNode->origin - pSelf->m_vCoverHome;
            if (delta.lengthSquared() > pSelf->m_fCoverLeashSquared) {
                continue;
            }
        } else {
            delta = pNode->origin - pSelf->m_vHome;
            if (delta.lengthSquared() > pSelf->m_fLeashSquared) {
                continue;
            }
        }
"""),
])
print("ok")
