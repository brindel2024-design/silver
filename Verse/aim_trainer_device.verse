# Entraîneur de visée pour une île UEFN.
# Des cibles apparaissent au hasard pendant une manche chronométrée :
# touche = 1 point, centre (bullseye) = 2 points, cible ratée = 0 point.

using { /Fortnite.com/Devices }
using { /Verse.org/Simulation }
using { /Verse.org/Random }
using { /UnrealEngine.com/Temporary/Diagnostics }

aim_trainer_device := class(creative_device):

    # Bouton qui lance une manche.
    @editable
    StartButton : button_device = button_device{}

    # Cibles de stand de tir placées sur l'île.
    @editable
    Targets : []shooting_range_target_device = array{}

    # Message HUD qui affiche le score et le temps restant.
    @editable
    ScoreHud : hud_message_device = hud_message_device{}

    # Durée d'une manche, en secondes.
    @editable
    RoundDuration : int = 30

    # Temps pendant lequel une cible reste levée, en secondes.
    @editable
    TargetLifetime : float = 1.5

    var Score : int = 0
    var Hits : int = 0
    var Misses : int = 0
    var TimeLeft : int = 0
    var LastIndex : int = -1

    StatusText<localizes>(T:int, S:int, H:int, M:int):message =
        "Temps : {T}s   Score : {S}   Touchées : {H}   Ratées : {M}"

    FinalText<localizes>(S:int, H:int, M:int):message =
        "Terminé ! Score : {S}   Touchées : {H}   Ratées : {M}"

    OnBegin<override>()<suspends>:void =
        for (Target : Targets):
            Target.PopDown()
        loop:
            StartButton.InteractedWithEvent.Await()
            StartButton.Disable()
            RunRound()
            StartButton.Enable()

    RunRound()<suspends>:void =
        set Score = 0
        set Hits = 0
        set Misses = 0
        set TimeLeft = RoundDuration
        ScoreHud.Show()
        UpdateHud()
        race:
            Countdown()
            SpawnTargets()
        for (Target : Targets):
            Target.PopDown()
        ScoreHud.SetText(FinalText(Score, Hits, Misses))
        ScoreHud.Show()

    Countdown()<suspends>:void =
        loop:
            Sleep(1.0)
            set TimeLeft -= 1
            UpdateHud()
            if (TimeLeft <= 0):
                break

    SpawnTargets()<suspends>:void =
        if (Targets.Length = 0):
            Print("aim_trainer_device : aucune cible assignée")
            return
        loop:
            Index := PickIndex()
            if (Target := Targets[Index]):
                Target.Reset()
                Target.PopUp()
                Points := race:
                    block:
                        Target.BullseyeHitEvent.Await()
                        2
                    block:
                        Target.HitEvent.Await()
                        1
                    block:
                        Sleep(TargetLifetime)
                        0
                Target.PopDown()
                if (Points > 0):
                    set Score += Points
                    set Hits += 1
                else:
                    set Misses += 1
                UpdateHud()
            Sleep(0.2)

    # Choisit une cible au hasard, différente de la précédente quand c'est possible.
    PickIndex():int =
        var Index : int = GetRandomInt(0, Targets.Length - 1)
        if (Targets.Length > 1 and Index = LastIndex):
            set Index = Mod[Index + 1, Targets.Length] or 0
        set LastIndex = Index
        Index

    UpdateHud():void =
        ScoreHud.SetText(StatusText(TimeLeft, Score, Hits, Misses))
