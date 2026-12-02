<?php

use App\Models\Agent;
use App\Models\EtatPaiement;
use App\Models\Mission;
use App\Models\OrdreMission;
use App\Models\User;

/*
 * Signataire non bénéficiaire : on ne contrôle, ne vise ni ne valide un état
 * dont on est bénéficiaire, et l'on ne valide pas son propre OM (circuit par
 * OM). La personne est reconnue par la fiche agent rattachée à son compte.
 */

beforeEach(function () {
    $this->admin = User::factory()->admin()->create();
    $this->gestionnaire = User::factory()->gestionnaireOm()->create();
    $this->controleur = User::factory()->controleur()->create();
    $this->daf = User::factory()->daf()->create();
    $this->dg = User::factory()->dg()->create(['name' => 'Richard DADA']);

    $this->mission = Mission::factory()->create();
    $this->agentDg = Agent::factory()->create(['nom' => 'DADA', 'prenoms' => 'Richard']);
    $this->omDg = OrdreMission::factory()->create([
        'mission_id' => $this->mission->id, 'agent_id' => $this->agentDg->id, 'statut' => 'IMPORTE',
        'montant_total' => 135000, 'avance' => 94500, 'reliquat' => 40500,
    ]);
    OrdreMission::factory()->create([
        'mission_id' => $this->mission->id, 'statut' => 'IMPORTE',
        'montant_total' => 90000, 'avance' => 63000, 'reliquat' => 27000,
    ]);
});

/** Récapitule l'état des avances et le mène jusqu'à l'étape voulue. */
function etatAvances(object $t, string $jusqua): EtatPaiement
{
    $t->actingAs($t->gestionnaire)->postJson("/api/missions/{$t->mission->id}/etat/recapituler")->assertOk();
    $etat = EtatPaiement::where('mission_id', $t->mission->id)->firstOrFail();
    if (in_array($jusqua, ['CONTROLE', 'VISA_DAF'], true)) {
        $t->actingAs($t->controleur)->postJson("/api/etats/{$etat->id}/controler")->assertOk();
    }
    if ($jusqua === 'VISA_DAF') {
        $t->actingAs($t->daf)->postJson("/api/etats/{$etat->id}/viser")->assertOk();
        $t->actingAs($t->daf)->putJson("/api/etats/{$etat->id}/numero", ['numero' => 'AV-1'])->assertOk();
    }

    return $etat->fresh();
}

it('refuse la validation finale au DG bénéficiaire de l’état', function () {
    $this->dg->update(['agent_id' => $this->agentDg->id]);
    $etat = etatAvances($this, 'VISA_DAF');

    $this->actingAs($this->dg)->postJson("/api/etats/{$etat->id}/approuver")
        ->assertStatus(422)
        ->assertJsonPath('errors.signataire.0', "Vous êtes bénéficiaire de cet état (OM {$this->omDg->reference_semo}) : sa signature revient à une autre personne.");
    expect($etat->fresh()->statut)->toBe('VISA_DAF');

    // Un autre DG, sans lien avec les bénéficiaires, valide.
    $autreDg = User::factory()->dg()->create();
    $this->actingAs($autreDg)->postJson("/api/etats/{$etat->id}/approuver")->assertOk();
});

it('refuse le contrôle et le visa à un signataire bénéficiaire', function () {
    $this->controleur->update(['agent_id' => $this->agentDg->id]);
    $etat = etatAvances($this, 'BROUILLON');
    $this->actingAs($this->controleur)->postJson("/api/etats/{$etat->id}/controler")
        ->assertStatus(422)->assertJsonValidationErrors('signataire');

    $this->controleur->update(['agent_id' => null]);
    $this->daf->update(['agent_id' => $this->agentDg->id]);
    $this->actingAs($this->controleur)->postJson("/api/etats/{$etat->id}/controler")->assertOk();
    $this->actingAs($this->daf)->postJson("/api/etats/{$etat->id}/viser")
        ->assertStatus(422)->assertJsonValidationErrors('signataire');
});

it('laisse signer un état dont on n’est pas bénéficiaire, même rattaché à une fiche', function () {
    $this->dg->update(['agent_id' => Agent::factory()->create()->id]);
    $etat = etatAvances($this, 'VISA_DAF');

    $this->actingAs($this->dg)->postJson("/api/etats/{$etat->id}/approuver")->assertOk();
});

it('refuse de valider son propre OM sur le circuit par OM', function () {
    $this->controleur->update(['agent_id' => $this->agentDg->id]);

    $this->actingAs($this->controleur)->postJson("/api/ordres/{$this->omDg->id}/valider")
        ->assertStatus(422)->assertJsonValidationErrors('signataire');
    expect($this->omDg->fresh()->statut)->toBe('IMPORTE');

    $autre = OrdreMission::where('mission_id', $this->mission->id)->where('id', '!=', $this->omDg->id)->firstOrFail();
    $this->actingAs($this->controleur)->postJson("/api/ordres/{$autre->id}/valider")->assertOk();
});

it('rattache une fiche agent à un compte, une seule fois', function () {
    $this->actingAs($this->admin)->putJson("/api/admin/users/{$this->dg->id}", ['agent_id' => $this->agentDg->id])
        ->assertOk()
        ->assertJsonPath('data.agent_id', $this->agentDg->id)
        ->assertJsonPath('data.agent.matricule', $this->agentDg->matricule);

    $this->actingAs($this->admin)->putJson("/api/admin/users/{$this->daf->id}", ['agent_id' => $this->agentDg->id])
        ->assertStatus(422)
        ->assertJsonPath('errors.agent_id.0', 'Cette fiche agent est déjà rattachée à un autre compte.');

    // Détacher la fiche.
    $this->actingAs($this->admin)->putJson("/api/admin/users/{$this->dg->id}", ['agent_id' => null])
        ->assertOk()->assertJsonPath('data.agent_id', null);
});
