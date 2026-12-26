"
I am a part of the planted library, which stands for Pharo when the tool is tested. Almost each of my methods and variables has something happen to it in the planted change: it is removed, renamed, moved, deprecated or written again. `PlantedChange` says what.

```smalltalk
PlantedArchive new oldest
```
"
Class {
	#name : 'PlantedArchive',
	#superclass : 'PlantedStore',
	#traits : 'TPlantedNamed',
	#classTraits : 'TPlantedNamed classTrait',
	#instVars : [
		'folder',
		'place'
	],
	#classVars : [
		'Kept',
		'Limit'
	],
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'class initialization' }
PlantedArchive class >> initialize [

	Smalltalk at: #PlantedDefaultArchive put: self
]

{ #category : 'printing' }
PlantedArchive >> archiveFooter [

	^ 'A archiveFooter'
]

{ #category : 'printing' }
PlantedArchive >> archiveHeader [

	^ 'A archiveHeader'
]

{ #category : 'accessing' }
PlantedArchive >> biggest [

	^ 'the biggest'
]

{ #category : 'adding' }
PlantedArchive >> carry: aName to: aPlace [

	^ aName , ' is in ' , aPlace
]

{ #category : 'initialization' }
PlantedArchive >> closeArchive [

	^ 'nobody can read ' , self printString , ' from now on'
]

{ #category : 'accessing' }
PlantedArchive >> dusty [

	^ 'full of dust'
]

{ #category : 'printing' }
PlantedArchive >> exportOn: aStream [

	aStream
		nextPutAll: 'archive';
		cr.
	#( 'one' 'two' 'three' ) do: [ :each |
			aStream
				nextPutAll: each;
				cr ].
	aStream
		nextPutAll: 'end of the archive';
		cr
]

{ #category : 'accessing' }
PlantedArchive >> hooks [

	^ Pragma allNamed: #plantedArchiveHook in: self class
]

{ #category : 'accessing' }
PlantedArchive >> newest [

	self deprecated: 'Use #youngest' transformWith: '`@archive newest' -> '`@archive youngest'.
	^ self youngest
]

{ #category : 'accessing' }
PlantedArchive >> oldest [

	^ 'the oldest'
]

{ #category : 'printing' }
PlantedArchive >> printed [

	^ self archiveHeader , ' ' , self archiveFooter
]

{ #category : 'initialization' }
PlantedArchive >> restore [

	^ 'restored by hand'
]

{ #category : 'accessing' }
PlantedArchive >> shelfLimit [

	^ 20
]

{ #category : 'accessing' }
PlantedArchive >> smallest [

	self deprecated: 'Nobody needs it'.
	^ 'the smallest'
]

{ #category : 'accessing' }
PlantedArchive >> youngest [

	^ 'the youngest'
]
