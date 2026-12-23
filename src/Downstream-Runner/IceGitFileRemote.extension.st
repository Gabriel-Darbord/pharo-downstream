Extension { #name : 'IceGitFileRemote' }

{ #category : '*Downstream-Runner' }
IceGitFileRemote >> projectPath [
	"Metacello asks it when two projects want the same one. A mirror is at <mirrors>/<host>/<owner>/<project>.git, so the last two names are what the address on the network would answer."

	^ '/' join: (((path pathString withoutSuffix: '.git') substrings: '/') last: 2)
]
