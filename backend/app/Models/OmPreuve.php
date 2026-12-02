<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

/**
 * Une preuve de mission jointe à un OM (attestation V-SEMO, photo, compte rendu).
 *
 * Le reliquat d'un OM n'est payable qu'avec au moins une preuve ACCEPTEE
 * (cf. Versement::scopeEligiblesLot). Le fichier vit sur le disque local privé,
 * jamais exposé directement : il est servi par l'API après contrôle des droits.
 * Cf. docs/preuves-mission.md.
 */
class OmPreuve extends Model
{
    use HasFactory;

    public const SOURCE_AGENT = 'AGENT';

    public const SOURCE_GUICHET = 'GUICHET';

    public const SOUMISE = 'SOUMISE';

    public const ACCEPTEE = 'ACCEPTEE';

    public const REFUSEE = 'REFUSEE';

    public const STATUTS = [self::SOUMISE, self::ACCEPTEE, self::REFUSEE];

    /** Types de fichiers admis (PDF ou photo). */
    public const MIMES = ['pdf', 'jpg', 'jpeg', 'png'];

    /** Taille maximale d'un fichier, en Ko. */
    public const TAILLE_MAX_KO = 5120;

    /** Nombre maximal de fichiers par dépôt. */
    public const FICHIERS_MAX = 5;

    protected $table = 'om_preuves';

    protected $fillable = [
        'ordre_mission_id',
        'depot',
        'source',
        'statut',
        'nom_original',
        'chemin',
        'mime',
        'taille',
        'empreinte',
        'reference',
        'date_realisation',
        'lieu',
        'motif_refus',
        'deposee_par',
        'verifiee_par',
        'verifiee_par_nom',
        'verifiee_le',
    ];

    /** Le chemin disque ne sort jamais de l'API. */
    protected $hidden = ['chemin'];

    protected function casts(): array
    {
        return [
            'taille' => 'integer',
            'date_realisation' => 'date',
            'verifiee_le' => 'datetime',
        ];
    }

    public function ordreMission(): BelongsTo
    {
        return $this->belongsTo(OrdreMission::class);
    }

    public function estImage(): bool
    {
        return str_starts_with((string) $this->mime, 'image/');
    }
}
