export type Identity = {
  // actorId: string | null;
  displayName: string | null;
  pictureUrl?: string | null;
  // permissions: string[] | null;
  roles: string[];
  issuer: string; 
  subject: string
};