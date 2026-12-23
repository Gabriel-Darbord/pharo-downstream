"
I put files where a project would download them to, so that its load needs no network.

The place is often inside the clone of a repository, which does not exist when the load starts, and Git refuses to clone into a folder that has files. So I look several times a second, and copy a file when the folder in `under` exists. I run at a high priority, because a load leaves no time to the others.

```smalltalk
(DsFilePlacer journal: aJournal files: { {
	'from' -> '/files/font.ttf'.
	'under' -> 'pharo-local/iceberg/owner/project'.
	'to' -> 'pharo-local/iceberg/owner/project/fonts/font.ttf' } asDictionary }) during: [ self load ]
```
"
Class {
	#name : 'DsFilePlacer',
	#superclass : 'Object',
	#instVars : [
		'journal',
		'files'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsFilePlacer class >> journal: aJournal files: aCollection [

	^ self new
		  journal: aJournal;
		  files: aCollection;
		  yourself
]

{ #category : 'evaluating' }
DsFilePlacer >> during: aBlock [

	| process |
	files ifEmpty: [ ^ aBlock value ].
	process := [ self placeAll ] forkAt: Processor lowIOPriority named: 'Downstream files'.
	^ aBlock ensure: [ process terminate ]
]

{ #category : 'accessing' }
DsFilePlacer >> files: aCollection [

	files := aCollection asOrderedCollection
]

{ #category : 'accessing' }
DsFilePlacer >> journal: aJournal [

	journal := aJournal
]

{ #category : 'private' }
DsFilePlacer >> place: aDictionary [
	"Answer whether the file is there now."

	| target |
	(aDictionary at: 'under') asFileReference exists ifFalse: [ ^ false ].
	target := (aDictionary at: 'to') asFileReference.
	target exists ifTrue: [ ^ true ].
	target parent ensureCreateDirectory.
	(aDictionary at: 'from') asFileReference copyTo: target.
	journal event: 'placed' with: { ('file' -> (aDictionary at: 'to')) }.
	^ true
]

{ #category : 'private' }
DsFilePlacer >> placeAll [

	[ files isEmpty ] whileFalse: [
			files removeAllSuchThat: [ :each | self place: each ].
			(Delay forMilliseconds: 200) wait ]
]
