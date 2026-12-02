<?php

use App\Models\OmPreuve;
use App\Models\OrdreMission;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Tests\TestCase;

uses(TestCase::class, RefreshDatabase::class)->in('Feature');
uses(TestCase::class)->in('Unit');

// Suite « mysql » : vrai serveur MySQL / MariaDB (db:backup, db:restore, verrous
// InnoDB). Ignorée sous SQLite ; sans RefreshDatabase (cf. Tests\Support\MysqlReel).
uses(TestCase::class)->group('mysql')->in('Mysql');

/**
 * Preuves de mission : justifie le reliquat de chaque OM de la mission (une
 * preuve ACCEPTEE par OM), condition de son paiement et de son inscription à
 * l'état des reliquats. Cf. docs/preuves-mission.md.
 */
function justifierReliquats(int $missionId): void
{
    OrdreMission::where('mission_id', $missionId)->get()->each(
        fn ($om) => OmPreuve::factory()->acceptee()->create(['ordre_mission_id' => $om->id]),
    );
}
