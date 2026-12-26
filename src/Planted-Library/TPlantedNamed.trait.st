"
I am a part of the planted library, which stands for Pharo when the tool is tested. I give a name to a store. The planted change removes `#nickname`.

```smalltalk
PlantedArchive new nickname
```
"
Trait {
	#name : 'TPlantedNamed',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'accessing' }
TPlantedNamed >> nickname [

	^ 'the old one'
]
